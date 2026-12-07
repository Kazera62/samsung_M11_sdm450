// SPDX-License-Identifier: GPL-2.0
/*
 * Boot heartbeat: periodically log uptime, online CPUs and CPU frequencies
 * during early boot so that the last message before a silent stop shows
 * how far the system got and what the CPUs were doing.
 */
#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/cpu.h>
#include <linux/cpufreq.h>
#include <linux/workqueue.h>
#include <linux/sched/clock.h>

#define BOOT_HB_END_MS		20000
#define BOOT_HB_FAST_END_MS	2500

static void boot_hb_fn(struct work_struct *w);
static DECLARE_DELAYED_WORK(boot_hb_work, boot_hb_fn);

static void boot_hb_fn(struct work_struct *w)
{
	u64 ms = local_clock() / 1000000;

	pr_info("boot-hb: t=%llums online=%*pbl f0=%u f4=%u\n", ms,
		cpumask_pr_args(cpu_online_mask),
		cpufreq_quick_get(0), cpufreq_quick_get(4));

	if (ms < BOOT_HB_END_MS)
		schedule_delayed_work(&boot_hb_work,
			msecs_to_jiffies(ms < BOOT_HB_FAST_END_MS ? 10 : 100));
}

static int __init boot_hb_init(void)
{
	schedule_delayed_work(&boot_hb_work, 0);
	return 0;
}
device_initcall(boot_hb_init);
