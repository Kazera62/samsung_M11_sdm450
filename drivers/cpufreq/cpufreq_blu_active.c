/*
 * drivers/cpufreq/cpufreq_blu_active.c
 *
 * Copyright (C) 2010 Google, Inc.
 * Copyright (C) 2015 engstk (changes for blu_active)
 *
 * This software is licensed under the terms of the GNU General Public
 * License version 2, as published by the Free Software Foundation, and
 * may be copied, distributed, and modified under those terms.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * Author: Mike Chan (mike@android.com)
 *
 * 4.9 port: the frequency selection and tunables follow blu_active. Sampling
 * is driven by the scheduler utilization hook plus a slack timer, with one
 * real-time kthread per policy.
 */

#define pr_fmt(fmt) "blu_active: " fmt

#include <linux/cpu.h>
#include <linux/cpufreq.h>
#include <linux/input.h>
#include <linux/irq_work.h>
#include <linux/kthread.h>
#include <linux/module.h>
#include <linux/sched.h>
#include <linux/sched/rt.h>
#include <linux/slab.h>
#include <linux/tick.h>
#include <linux/timer.h>

#define DEFAULT_GO_HISPEED_LOAD		99
#define DEFAULT_MIN_SAMPLE_TIME		(80 * USEC_PER_MSEC)
#define DEFAULT_TIMER_RATE		(20 * USEC_PER_MSEC)
#define DEFAULT_ABOVE_HISPEED_DELAY	DEFAULT_TIMER_RATE
#define DEFAULT_TIMER_SLACK		(4 * DEFAULT_TIMER_RATE)
#define DEFAULT_LOW_LOAD_DOWN_THRESHOLD	10
/* Frequency floor applied for a short time after an input event. */
#define DEFAULT_INPUT_BOOST_FREQ	1401600

static unsigned int default_above_hispeed_delay[] = {
	DEFAULT_ABOVE_HISPEED_DELAY };

struct blu_tunables {
	struct gov_attr_set attr_set;
	/* Frequency to bump to on a load burst (0: policy maximum). */
	unsigned int hispeed_freq;
	/* Go to hispeed_freq at or above this load. */
	unsigned int go_hispeed_load;
	/* Minimum time at a frequency before ramping down (us). */
	unsigned int min_sample_time;
	/* Sampling period (us). */
	unsigned int timer_rate;
	/* Extra idle delay before re-evaluating (us), -1 to disable. */
	int timer_slack;
	/* Wait before raising the frequency above hispeed_freq (us). */
	spinlock_t above_hispeed_delay_lock;
	unsigned int *above_hispeed_delay;
	int nabove_hispeed_delay;
	unsigned int boostpulse_duration;
	u64 boostpulse_endtime;
	unsigned int input_boost_freq;
	unsigned int io_is_busy;
	unsigned int max_freq_hysteresis;
	/* Use the minimum frequency at or below this load. */
	unsigned int low_load_down_threshold;
};

struct blu_policy {
	struct cpufreq_policy *policy;
	struct blu_tunables *tunables;
	struct list_head tunables_hook;

	struct irq_work irq_work;
	struct kthread_work work;
	struct kthread_worker worker;
	struct task_struct *thread;
	struct timer_list slack_timer;
	atomic_t irq_work_pending;
	u64 next_eval_jiffy;

	/* Protects everything below and frequency changes. */
	struct mutex work_lock;
	bool enabled;
	unsigned int target_freq;
	unsigned int floor_freq;
	u64 floor_validate_time;
	u64 hispeed_validate_time;
	u64 max_freq_hyst_start_time;
};

struct blu_cpu {
	struct update_util_data update_util;
	struct blu_policy *hook_policy;
	/* Protects the load tracking fields below. */
	spinlock_t load_lock;
	struct blu_policy *load_policy;
	u64 time_in_idle;
	u64 time_in_idle_timestamp;
	u64 cputime_speedadj;
	u64 cputime_speedadj_timestamp;
};

static DEFINE_PER_CPU(struct blu_cpu, blu_cpu);

static struct blu_tunables *global_tunables;
static DEFINE_MUTEX(global_tunables_lock);

/* Time of the last input event in us. */
static u64 last_input_time;

static struct cpufreq_governor blu_active_gov;

/******************** load tracking and frequency selection ***************/

static u64 round_to_nw_start(u64 jif, unsigned int timer_rate)
{
	u32 step = max_t(unsigned long, usecs_to_jiffies(timer_rate), 1);

	do_div(jif, step);
	return (jif + 1) * step;
}

/* Caller holds bc->load_lock and bc->load_policy is set. */
static void blu_update_load(struct blu_cpu *bc, int cpu)
{
	struct blu_policy *bp = bc->load_policy;
	u64 now, now_idle, delta_idle, delta_time, active_time;

	now_idle = get_cpu_idle_time(cpu, &now, bp->tunables->io_is_busy);
	delta_idle = now_idle - bc->time_in_idle;
	delta_time = now - bc->time_in_idle_timestamp;
	active_time = delta_time > delta_idle ? delta_time - delta_idle : 0;

	bc->cputime_speedadj += active_time * bp->policy->cur;
	bc->time_in_idle = now_idle;
	bc->time_in_idle_timestamp = now;
}

/*
 * Return the highest frequency-weighted load (percent * kHz) of the policy
 * CPUs since the previous call, and start a new sampling period.
 */
static unsigned int blu_sample_load(struct blu_policy *bp, bool *valid)
{
	unsigned int cpu, max_loadadjfreq = 0;
	unsigned long flags;

	*valid = false;

	for_each_cpu(cpu, bp->policy->cpus) {
		struct blu_cpu *bc = &per_cpu(blu_cpu, cpu);
		u64 delta_time;

		spin_lock_irqsave(&bc->load_lock, flags);
		if (bc->load_policy == bp) {
			blu_update_load(bc, cpu);
			delta_time = bc->time_in_idle_timestamp -
				     bc->cputime_speedadj_timestamp;
			if (delta_time) {
				u64 adj = div64_u64(bc->cputime_speedadj,
						    delta_time);

				max_loadadjfreq = max(max_loadadjfreq,
						(unsigned int)adj * 100);
				*valid = true;
			}
			bc->cputime_speedadj = 0;
			bc->cputime_speedadj_timestamp =
						bc->time_in_idle_timestamp;
		}
		spin_unlock_irqrestore(&bc->load_lock, flags);
	}

	return max_loadadjfreq;
}

static unsigned int freq_to_above_hispeed_delay(struct blu_tunables *tunables,
						unsigned int freq)
{
	unsigned long flags;
	unsigned int ret;
	int i;

	spin_lock_irqsave(&tunables->above_hispeed_delay_lock, flags);
	for (i = 0; i < tunables->nabove_hispeed_delay - 1 &&
		    freq >= tunables->above_hispeed_delay[i + 1]; i += 2)
		;
	ret = tunables->above_hispeed_delay[i];
	spin_unlock_irqrestore(&tunables->above_hispeed_delay_lock, flags);

	return ret;
}

/* Caller holds bp->work_lock. */
static void blu_choose_freq(struct blu_policy *bp, unsigned int cpu_load,
			    u64 now)
{
	struct blu_tunables *tunables = bp->tunables;
	struct cpufreq_policy *policy = bp->policy;
	unsigned int hispeed_freq = tunables->hispeed_freq;
	unsigned int new_freq, linear_freq;
	bool boosted;
	int index;

	boosted = now < tunables->boostpulse_endtime;
	if (now < READ_ONCE(last_input_time) + tunables->boostpulse_duration)
		boosted = true;

	/* Proportional to the load between the policy limits. */
	linear_freq = policy->min +
		div_u64((u64)cpu_load * (policy->max - policy->min), 100);

	if (cpu_load >= tunables->go_hispeed_load) {
		if (policy->cur < hispeed_freq)
			new_freq = hispeed_freq;
		else
			new_freq = max(linear_freq, hispeed_freq);
	} else if (cpu_load <= tunables->low_load_down_threshold) {
		new_freq = policy->cpuinfo.min_freq;
	} else {
		new_freq = linear_freq;
	}

	if (boosted)
		new_freq = max(new_freq, tunables->input_boost_freq);

	if (policy->cur >= hispeed_freq && new_freq > policy->cur &&
	    now - bp->hispeed_validate_time <
	    freq_to_above_hispeed_delay(tunables, policy->cur))
		return;

	index = cpufreq_frequency_table_target(policy, new_freq,
					       CPUFREQ_RELATION_L);
	new_freq = policy->freq_table[index].frequency;

	if (new_freq < bp->target_freq &&
	    now - bp->max_freq_hyst_start_time < tunables->max_freq_hysteresis)
		return;

	/*
	 * Do not scale below floor_freq unless it has been held for the
	 * minimum sample time since it was last validated.
	 */
	if (new_freq < bp->floor_freq &&
	    now - bp->floor_validate_time < tunables->min_sample_time)
		return;

	/*
	 * A boost up to hispeed_freq does not move the floor, so the speed may
	 * drop as soon as the boost expires.
	 */
	if (!boosted || new_freq > hispeed_freq) {
		bp->floor_freq = new_freq;
		bp->floor_validate_time = now;
	}

	if (new_freq >= policy->max)
		bp->max_freq_hyst_start_time = now;

	if (bp->target_freq != new_freq) {
		bp->target_freq = new_freq;
		bp->hispeed_validate_time = now;
	}
}

/* Caller holds bp->work_lock. */
static void blu_arm_slack_timer(struct blu_policy *bp)
{
	struct blu_tunables *tunables = bp->tunables;
	unsigned long delay;

	if (tunables->timer_slack < 0 || bp->target_freq <= bp->policy->min) {
		del_timer(&bp->slack_timer);
		return;
	}

	delay = usecs_to_jiffies(tunables->timer_rate) +
		usecs_to_jiffies(tunables->timer_slack);
	mod_timer(&bp->slack_timer, jiffies + max(delay, 1UL));
}

static void blu_work(struct kthread_work *work)
{
	struct blu_policy *bp = container_of(work, struct blu_policy, work);
	struct cpufreq_policy *policy = bp->policy;
	unsigned int loadadjfreq;
	u64 now_jiffy;
	bool valid;

	mutex_lock(&bp->work_lock);
	if (!bp->enabled)
		goto unlock;

	now_jiffy = get_jiffies_64();
	if (now_jiffy < bp->next_eval_jiffy)
		goto unlock;
	WRITE_ONCE(bp->next_eval_jiffy,
		   round_to_nw_start(now_jiffy, bp->tunables->timer_rate));

	loadadjfreq = blu_sample_load(bp, &valid);
	if (valid && policy->cur) {
		blu_choose_freq(bp, loadadjfreq / policy->cur,
				ktime_to_us(ktime_get()));

		if (bp->target_freq != policy->cur)
			__cpufreq_driver_target(policy, bp->target_freq,
						CPUFREQ_RELATION_H);
	}

	blu_arm_slack_timer(bp);
unlock:
	mutex_unlock(&bp->work_lock);
}

static void blu_slack_timer(unsigned long data)
{
	struct blu_policy *bp = (struct blu_policy *)data;

	kthread_queue_work(&bp->worker, &bp->work);
}

static void blu_irq_work(struct irq_work *irq_work)
{
	struct blu_policy *bp = container_of(irq_work, struct blu_policy,
					     irq_work);

	kthread_queue_work(&bp->worker, &bp->work);
	atomic_set(&bp->irq_work_pending, 0);
}

/* Called by the scheduler with the runqueue lock held. */
static void blu_update_util(struct update_util_data *data, u64 time,
			    unsigned int flags)
{
	struct blu_cpu *bc = container_of(data, struct blu_cpu, update_util);
	struct blu_policy *bp = bc->hook_policy;

	if (flags & SCHED_CPUFREQ_INTERCLUSTER_MIG)
		return;

	if (get_jiffies_64() < READ_ONCE(bp->next_eval_jiffy))
		return;

	if (!atomic_cmpxchg(&bp->irq_work_pending, 0, 1))
		irq_work_queue(&bp->irq_work);
}

static int blu_transition_notifier(struct notifier_block *nb,
				   unsigned long val, void *data)
{
	struct cpufreq_freqs *freqs = data;
	struct blu_cpu *bc = &per_cpu(blu_cpu, freqs->cpu);
	unsigned long flags;

	/* Account the elapsed time at the old frequency. */
	if (val != CPUFREQ_PRECHANGE)
		return 0;

	spin_lock_irqsave(&bc->load_lock, flags);
	if (bc->load_policy)
		blu_update_load(bc, freqs->cpu);
	spin_unlock_irqrestore(&bc->load_lock, flags);

	return 0;
}

static struct notifier_block blu_transition_nb = {
	.notifier_call = blu_transition_notifier,
};

/******************************* input boost ******************************/

static void blu_input_event(struct input_handle *handle, unsigned int type,
			    unsigned int code, int value)
{
	if (type == EV_SYN && code == SYN_REPORT)
		WRITE_ONCE(last_input_time, ktime_to_us(ktime_get()));
}

static int blu_input_connect(struct input_handler *handler,
			     struct input_dev *dev,
			     const struct input_device_id *id)
{
	struct input_handle *handle;
	int ret;

	handle = kzalloc(sizeof(*handle), GFP_KERNEL);
	if (!handle)
		return -ENOMEM;

	handle->dev = dev;
	handle->handler = handler;
	handle->name = "cpufreq_blu_active";

	ret = input_register_handle(handle);
	if (ret)
		goto free;

	ret = input_open_device(handle);
	if (ret)
		goto unregister;

	return 0;

unregister:
	input_unregister_handle(handle);
free:
	kfree(handle);
	return ret;
}

static void blu_input_disconnect(struct input_handle *handle)
{
	input_close_device(handle);
	input_unregister_handle(handle);
	kfree(handle);
}

static const struct input_device_id blu_input_ids[] = {
	/* multi-touch touchscreen */
	{
		.flags = INPUT_DEVICE_ID_MATCH_EVBIT |
			 INPUT_DEVICE_ID_MATCH_ABSBIT,
		.evbit = { BIT_MASK(EV_ABS) },
		.absbit = { [BIT_WORD(ABS_MT_POSITION_X)] =
			    BIT_MASK(ABS_MT_POSITION_X) |
			    BIT_MASK(ABS_MT_POSITION_Y) },
	},
	/* touchpad */
	{
		.flags = INPUT_DEVICE_ID_MATCH_KEYBIT |
			 INPUT_DEVICE_ID_MATCH_ABSBIT,
		.keybit = { [BIT_WORD(BTN_TOUCH)] = BIT_MASK(BTN_TOUCH) },
		.absbit = { [BIT_WORD(ABS_X)] =
			    BIT_MASK(ABS_X) | BIT_MASK(ABS_Y) },
	},
	{ },
};

static struct input_handler blu_input_handler = {
	.event		= blu_input_event,
	.connect	= blu_input_connect,
	.disconnect	= blu_input_disconnect,
	.name		= "cpufreq_blu_active",
	.id_table	= blu_input_ids,
};

/***************************** sysfs interface ****************************/

static inline struct blu_tunables *to_blu_tunables(struct gov_attr_set *set)
{
	return container_of(set, struct blu_tunables, attr_set);
}

#define blu_show(name, fmt)						\
static ssize_t name##_show(struct gov_attr_set *set, char *buf)		\
{									\
	return scnprintf(buf, PAGE_SIZE, fmt "\n",			\
			 to_blu_tunables(set)->name);			\
}

#define blu_store_uint(name, min_val, max_val)				\
static ssize_t name##_store(struct gov_attr_set *set, const char *buf,	\
			    size_t count)				\
{									\
	unsigned int val;						\
									\
	if (kstrtouint(buf, 0, &val) ||					\
	    val < (min_val) || val > (max_val))				\
		return -EINVAL;						\
									\
	to_blu_tunables(set)->name = val;				\
	return count;							\
}

#define blu_attr(name, min_val, max_val)				\
blu_show(name, "%u")							\
blu_store_uint(name, min_val, max_val)					\
static struct governor_attr name##_attr = __ATTR(name, 0644,		\
					name##_show, name##_store)

blu_attr(hispeed_freq, 0, UINT_MAX);
blu_attr(go_hispeed_load, 1, UINT_MAX);
blu_attr(min_sample_time, 0, UINT_MAX);
blu_attr(boostpulse_duration, 0, UINT_MAX);
blu_attr(input_boost_freq, 0, UINT_MAX);
blu_attr(io_is_busy, 0, 1);
blu_attr(max_freq_hysteresis, 0, UINT_MAX);
blu_attr(low_load_down_threshold, 0, 100);

blu_show(timer_rate, "%u")

static ssize_t timer_rate_store(struct gov_attr_set *set, const char *buf,
				size_t count)
{
	unsigned int val;

	if (kstrtouint(buf, 0, &val) || !val || val > USEC_PER_SEC)
		return -EINVAL;

	/* Round up to a whole number of jiffies. */
	to_blu_tunables(set)->timer_rate =
			jiffies_to_usecs(usecs_to_jiffies(val));
	return count;
}

static struct governor_attr timer_rate_attr =
	__ATTR(timer_rate, 0644, timer_rate_show, timer_rate_store);

blu_show(timer_slack, "%d")

static ssize_t timer_slack_store(struct gov_attr_set *set, const char *buf,
				 size_t count)
{
	int val;

	if (kstrtoint(buf, 0, &val) || val < -1)
		return -EINVAL;

	to_blu_tunables(set)->timer_slack = val;
	return count;
}

static struct governor_attr timer_slack_attr =
	__ATTR(timer_slack, 0644, timer_slack_show, timer_slack_store);

static ssize_t above_hispeed_delay_show(struct gov_attr_set *set, char *buf)
{
	struct blu_tunables *tunables = to_blu_tunables(set);
	unsigned long flags;
	ssize_t ret = 0;
	int i;

	spin_lock_irqsave(&tunables->above_hispeed_delay_lock, flags);
	for (i = 0; i < tunables->nabove_hispeed_delay; i++)
		ret += scnprintf(buf + ret, PAGE_SIZE - ret, "%u%s",
				 tunables->above_hispeed_delay[i],
				 i & 0x1 ? ":" : " ");
	spin_unlock_irqrestore(&tunables->above_hispeed_delay_lock, flags);
	buf[ret - 1] = '\n';

	return ret;
}

/* Format: "delay [freq:delay ...]" */
static unsigned int *blu_parse_table(const char *buf, int *num_tokens)
{
	const char *cp = buf;
	unsigned int *table;
	int ntokens = 1;
	int i = 0;

	while ((cp = strpbrk(cp + 1, " :")))
		ntokens++;

	if (!(ntokens & 0x1))
		return ERR_PTR(-EINVAL);

	table = kmalloc_array(ntokens, sizeof(*table), GFP_KERNEL);
	if (!table)
		return ERR_PTR(-ENOMEM);

	cp = buf;
	while (i < ntokens) {
		if (sscanf(cp, "%u", &table[i++]) != 1)
			goto invalid;

		cp = strpbrk(cp, " :");
		if (!cp)
			break;
		cp++;
	}

	if (i != ntokens)
		goto invalid;

	*num_tokens = ntokens;
	return table;

invalid:
	kfree(table);
	return ERR_PTR(-EINVAL);
}

static ssize_t above_hispeed_delay_store(struct gov_attr_set *set,
					 const char *buf, size_t count)
{
	struct blu_tunables *tunables = to_blu_tunables(set);
	unsigned int *table, *old;
	unsigned long flags;
	int ntokens;

	table = blu_parse_table(buf, &ntokens);
	if (IS_ERR(table))
		return PTR_ERR(table);

	spin_lock_irqsave(&tunables->above_hispeed_delay_lock, flags);
	old = tunables->above_hispeed_delay;
	tunables->above_hispeed_delay = table;
	tunables->nabove_hispeed_delay = ntokens;
	spin_unlock_irqrestore(&tunables->above_hispeed_delay_lock, flags);

	if (old != default_above_hispeed_delay)
		kfree(old);

	return count;
}

static struct governor_attr above_hispeed_delay_attr =
	__ATTR(above_hispeed_delay, 0644, above_hispeed_delay_show,
	       above_hispeed_delay_store);

/* Raise every policy using these tunables to hispeed_freq for a while. */
static ssize_t boostpulse_store(struct gov_attr_set *set, const char *buf,
				size_t count)
{
	struct blu_tunables *tunables = to_blu_tunables(set);
	struct blu_policy *bp;
	unsigned int val;
	u64 now;

	if (kstrtouint(buf, 0, &val))
		return -EINVAL;

	now = ktime_to_us(ktime_get());
	tunables->boostpulse_endtime = now + tunables->boostpulse_duration;

	list_for_each_entry(bp, &set->policy_list, tunables_hook) {
		mutex_lock(&bp->work_lock);
		if (bp->enabled && bp->target_freq < tunables->hispeed_freq) {
			bp->target_freq = min(tunables->hispeed_freq,
					      bp->policy->max);
			bp->floor_freq = bp->target_freq;
			bp->floor_validate_time = now;
			bp->hispeed_validate_time = now;
			__cpufreq_driver_target(bp->policy, bp->target_freq,
						CPUFREQ_RELATION_H);
			blu_arm_slack_timer(bp);
		}
		mutex_unlock(&bp->work_lock);
	}

	return count;
}

static struct governor_attr boostpulse_attr =
	__ATTR(boostpulse, 0200, NULL, boostpulse_store);

static struct attribute *blu_attributes[] = {
	&above_hispeed_delay_attr.attr,
	&hispeed_freq_attr.attr,
	&go_hispeed_load_attr.attr,
	&min_sample_time_attr.attr,
	&timer_rate_attr.attr,
	&timer_slack_attr.attr,
	&boostpulse_attr.attr,
	&boostpulse_duration_attr.attr,
	&input_boost_freq_attr.attr,
	&io_is_busy_attr.attr,
	&max_freq_hysteresis_attr.attr,
	&low_load_down_threshold_attr.attr,
	NULL
};

static void blu_tunables_free(struct kobject *kobj)
{
	struct gov_attr_set *set = container_of(kobj, struct gov_attr_set, kobj);
	struct blu_tunables *tunables = to_blu_tunables(set);

	if (tunables->above_hispeed_delay != default_above_hispeed_delay)
		kfree(tunables->above_hispeed_delay);
	kfree(tunables);
}

static struct kobj_type blu_tunables_ktype = {
	.default_attrs = blu_attributes,
	.sysfs_ops = &governor_sysfs_ops,
	.release = blu_tunables_free,
};

/************************** governor interface ****************************/

static struct blu_policy *blu_policy_alloc(struct cpufreq_policy *policy)
{
	struct sched_param param = { .sched_priority = MAX_RT_PRIO - 1 };
	struct blu_policy *bp;
	int ret;

	bp = kzalloc(sizeof(*bp), GFP_KERNEL);
	if (!bp)
		return ERR_PTR(-ENOMEM);

	bp->policy = policy;
	mutex_init(&bp->work_lock);
	init_irq_work(&bp->irq_work, blu_irq_work);
	kthread_init_work(&bp->work, blu_work);
	kthread_init_worker(&bp->worker);
	setup_timer(&bp->slack_timer, blu_slack_timer, (unsigned long)bp);

	bp->thread = kthread_create(kthread_worker_fn, &bp->worker,
				    "cfblu_active:%d",
				    cpumask_first(policy->related_cpus));
	if (IS_ERR(bp->thread)) {
		ret = PTR_ERR(bp->thread);
		kfree(bp);
		return ERR_PTR(ret);
	}

	ret = sched_setscheduler_nocheck(bp->thread, SCHED_FIFO, &param);
	if (ret) {
		kthread_stop(bp->thread);
		kfree(bp);
		return ERR_PTR(ret);
	}

	kthread_bind_mask(bp->thread, policy->related_cpus);
	wake_up_process(bp->thread);

	return bp;
}

static void blu_policy_free(struct blu_policy *bp)
{
	kthread_flush_worker(&bp->worker);
	kthread_stop(bp->thread);
	mutex_destroy(&bp->work_lock);
	kfree(bp);
}

static struct blu_tunables *blu_tunables_alloc(struct blu_policy *bp)
{
	struct blu_tunables *tunables;

	tunables = kzalloc(sizeof(*tunables), GFP_KERNEL);
	if (!tunables)
		return NULL;

	tunables->go_hispeed_load = DEFAULT_GO_HISPEED_LOAD;
	tunables->min_sample_time = DEFAULT_MIN_SAMPLE_TIME;
	tunables->timer_rate = DEFAULT_TIMER_RATE;
	tunables->timer_slack = DEFAULT_TIMER_SLACK;
	tunables->boostpulse_duration = DEFAULT_MIN_SAMPLE_TIME;
	tunables->input_boost_freq = DEFAULT_INPUT_BOOST_FREQ;
	tunables->low_load_down_threshold = DEFAULT_LOW_LOAD_DOWN_THRESHOLD;
	spin_lock_init(&tunables->above_hispeed_delay_lock);
	tunables->above_hispeed_delay = default_above_hispeed_delay;
	tunables->nabove_hispeed_delay =
				ARRAY_SIZE(default_above_hispeed_delay);
	gov_attr_set_init(&tunables->attr_set, &bp->tunables_hook);

	return tunables;
}

static int blu_init(struct cpufreq_policy *policy)
{
	struct blu_tunables *tunables;
	struct blu_policy *bp;
	int ret = 0;

	if (policy->governor_data)
		return -EBUSY;

	bp = blu_policy_alloc(policy);
	if (IS_ERR(bp))
		return PTR_ERR(bp);

	mutex_lock(&global_tunables_lock);

	if (global_tunables) {
		bp->tunables = global_tunables;
		policy->governor_data = bp;
		gov_attr_set_get(&global_tunables->attr_set,
				 &bp->tunables_hook);
		goto unlock;
	}

	tunables = blu_tunables_alloc(bp);
	if (!tunables) {
		ret = -ENOMEM;
		goto free_policy;
	}

	bp->tunables = tunables;
	policy->governor_data = bp;
	if (!have_governor_per_policy())
		global_tunables = tunables;

	ret = kobject_init_and_add(&tunables->attr_set.kobj,
				   &blu_tunables_ktype,
				   get_governor_parent_kobj(policy), "%s",
				   blu_active_gov.name);
	if (ret) {
		policy->governor_data = NULL;
		global_tunables = NULL;
		kobject_put(&tunables->attr_set.kobj);
		goto free_policy;
	}

unlock:
	mutex_unlock(&global_tunables_lock);
	return 0;

free_policy:
	mutex_unlock(&global_tunables_lock);
	blu_policy_free(bp);
	pr_err("initialization failed (error %d)\n", ret);
	return ret;
}

static void blu_exit(struct cpufreq_policy *policy)
{
	struct blu_policy *bp = policy->governor_data;

	mutex_lock(&global_tunables_lock);
	if (!gov_attr_set_put(&bp->tunables->attr_set, &bp->tunables_hook) &&
	    !have_governor_per_policy())
		global_tunables = NULL;
	policy->governor_data = NULL;
	mutex_unlock(&global_tunables_lock);

	blu_policy_free(bp);
}

static int blu_start(struct cpufreq_policy *policy)
{
	struct blu_policy *bp = policy->governor_data;
	u64 now = ktime_to_us(ktime_get());
	unsigned long flags;
	unsigned int cpu;

	mutex_lock(&bp->work_lock);

	if (!bp->tunables->hispeed_freq)
		bp->tunables->hispeed_freq = policy->max;

	bp->target_freq = policy->cur;
	bp->floor_freq = policy->cur;
	bp->floor_validate_time = now;
	bp->hispeed_validate_time = now;
	bp->max_freq_hyst_start_time = 0;
	bp->next_eval_jiffy = round_to_nw_start(get_jiffies_64(),
						bp->tunables->timer_rate);
	atomic_set(&bp->irq_work_pending, 0);

	for_each_cpu(cpu, policy->cpus) {
		struct blu_cpu *bc = &per_cpu(blu_cpu, cpu);

		spin_lock_irqsave(&bc->load_lock, flags);
		bc->load_policy = bp;
		bc->time_in_idle = get_cpu_idle_time(cpu,
						&bc->time_in_idle_timestamp,
						bp->tunables->io_is_busy);
		bc->cputime_speedadj = 0;
		bc->cputime_speedadj_timestamp = bc->time_in_idle_timestamp;
		spin_unlock_irqrestore(&bc->load_lock, flags);
	}

	bp->enabled = true;
	blu_arm_slack_timer(bp);
	mutex_unlock(&bp->work_lock);

	for_each_cpu(cpu, policy->cpus) {
		struct blu_cpu *bc = &per_cpu(blu_cpu, cpu);

		bc->hook_policy = bp;
		cpufreq_add_update_util_hook(cpu, &bc->update_util,
					     blu_update_util);
	}

	return 0;
}

static void blu_stop(struct cpufreq_policy *policy)
{
	struct blu_policy *bp = policy->governor_data;
	unsigned long flags;
	unsigned int cpu;

	for_each_cpu(cpu, policy->cpus)
		cpufreq_remove_update_util_hook(cpu);
	synchronize_sched();

	/* No further timer arming once enabled is clear. */
	mutex_lock(&bp->work_lock);
	bp->enabled = false;
	mutex_unlock(&bp->work_lock);

	irq_work_sync(&bp->irq_work);
	del_timer_sync(&bp->slack_timer);
	kthread_cancel_work_sync(&bp->work);

	for_each_cpu(cpu, policy->cpus) {
		struct blu_cpu *bc = &per_cpu(blu_cpu, cpu);

		spin_lock_irqsave(&bc->load_lock, flags);
		bc->load_policy = NULL;
		spin_unlock_irqrestore(&bc->load_lock, flags);
	}
}

static void blu_limits(struct cpufreq_policy *policy)
{
	struct blu_policy *bp = policy->governor_data;

	mutex_lock(&bp->work_lock);
	if (policy->max < policy->cur)
		__cpufreq_driver_target(policy, policy->max,
					CPUFREQ_RELATION_H);
	else if (policy->min > policy->cur)
		__cpufreq_driver_target(policy, policy->min,
					CPUFREQ_RELATION_L);

	bp->target_freq = clamp(bp->target_freq, policy->min, policy->max);
	if (bp->enabled)
		blu_arm_slack_timer(bp);
	mutex_unlock(&bp->work_lock);
}

static struct cpufreq_governor blu_active_gov = {
	.name			= "blu_active",
	.max_transition_latency	= 10000000,
	.owner			= THIS_MODULE,
	.init			= blu_init,
	.exit			= blu_exit,
	.start			= blu_start,
	.stop			= blu_stop,
	.limits			= blu_limits,
};

#ifdef CONFIG_CPU_FREQ_DEFAULT_GOV_BLU_ACTIVE
struct cpufreq_governor *cpufreq_default_governor(void)
{
	return &blu_active_gov;
}
#endif

static int __init blu_active_register(void)
{
	unsigned int cpu;
	int ret;

	for_each_possible_cpu(cpu)
		spin_lock_init(&per_cpu(blu_cpu, cpu).load_lock);

	ret = cpufreq_register_notifier(&blu_transition_nb,
					CPUFREQ_TRANSITION_NOTIFIER);
	if (ret)
		return ret;

	/* The governor still works without the input boost. */
	if (input_register_handler(&blu_input_handler))
		pr_warn("input boost unavailable\n");

	return cpufreq_register_governor(&blu_active_gov);
}
fs_initcall(blu_active_register);
