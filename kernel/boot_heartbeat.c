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
#include <linux/power_supply.h>

#define BOOT_HB_END_MS		120000
#define BOOT_HB_SLOW_MS		20000
#define BOOT_HB_PS_PERIOD_MS	2000
#define BOOT_HB_FAST_END_MS	2500

static void boot_hb_fn(struct work_struct *w);
static DECLARE_DELAYED_WORK(boot_hb_work, boot_hb_fn);

static void boot_hb_ps(const char *name)
{
	struct power_supply *psy = power_supply_get_by_name(name);
	union power_supply_propval cap, tmp, volt, stat, cur, pres;
	int rc_cap, rc_tmp, rc_volt, rc_stat, rc_cur, rc_pres;

	if (!psy)
		return;
	rc_cap = power_supply_get_property(psy, POWER_SUPPLY_PROP_CAPACITY, &cap);
	rc_tmp = power_supply_get_property(psy, POWER_SUPPLY_PROP_TEMP, &tmp);
	rc_volt = power_supply_get_property(psy, POWER_SUPPLY_PROP_VOLTAGE_NOW, &volt);
	rc_stat = power_supply_get_property(psy, POWER_SUPPLY_PROP_STATUS, &stat);
	rc_cur = power_supply_get_property(psy, POWER_SUPPLY_PROP_CURRENT_NOW, &cur);
	rc_pres = power_supply_get_property(psy, POWER_SUPPLY_PROP_PRESENT, &pres);
	pr_info("boot-hb: ps=%s cap=%d(%d) temp=%d(%d) volt=%d(%d) stat=%d(%d) cur=%d(%d) pres=%d(%d)\n",
		name, cap.intval, rc_cap, tmp.intval, rc_tmp, volt.intval,
		rc_volt, stat.intval, rc_stat, cur.intval, rc_cur,
		pres.intval, rc_pres);
	power_supply_put(psy);
}

static void boot_hb_fn(struct work_struct *w)
{
	u64 ms = local_clock() / 1000000;
	static u64 last_ps;

	if (ms - last_ps >= BOOT_HB_PS_PERIOD_MS) {
		last_ps = ms;
		boot_hb_ps("battery");
		boot_hb_ps("bms");
		boot_hb_ps("usb");
	}

	pr_info("boot-hb: t=%llums online=%*pbl f0=%u f4=%u\n", ms,
		cpumask_pr_args(cpu_online_mask),
		cpufreq_quick_get(0), cpufreq_quick_get(4));

	if (ms < BOOT_HB_END_MS)
		schedule_delayed_work(&boot_hb_work,
			msecs_to_jiffies(ms < BOOT_HB_FAST_END_MS ? 10 :
					 ms < BOOT_HB_SLOW_MS ? 100 : 500));
}

static int __init boot_hb_init(void)
{
	schedule_delayed_work(&boot_hb_work, 0);
	return 0;
}
device_initcall(boot_hb_init);
