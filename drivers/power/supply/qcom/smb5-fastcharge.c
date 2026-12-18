/*
 * Force Fast Charge for the QPNP SMB5 charger.
 *
 * A standard USB data port (SDP) is limited to 500 mA, or 900 mA for USB 3.
 * When enabled, the input current limit of an SDP connection is raised to
 * the selected level and the charger runs in high-current mode. Automatic
 * input current limiting (AICL) still lowers the current when the source
 * cannot supply it.
 *
 * Sysfs directory: /sys/kernel/fast_charge/
 */

#include <linux/kernel.h>
#include <linux/init.h>
#include <linux/kobject.h>
#include <linux/sysfs.h>
#include <linux/power_supply.h>
#include <linux/regulator/driver.h>
#include <linux/regulator/consumer.h>
#include <linux/extcon.h>
#include <linux/alarmtimer.h>
#include <linux/pmic-voter.h>
#include "smb5-lib.h"

#define FFC_DEFAULT_MA	1000

static const unsigned int ffc_levels_ma[] = { 500, 900, 1000, 1200, 1500 };

static struct smb_charger *ffc_chg;
static struct kobject *ffc_kobj;
static bool ffc_enabled;
static unsigned int ffc_level_ma = FFC_DEFAULT_MA;

/* Input current limit to force for an SDP connection, 0 when disabled. */
int smblib_force_fast_charge_ua(void)
{
	if (!READ_ONCE(ffc_enabled))
		return 0;

	return READ_ONCE(ffc_level_ma) * 1000;
}

static void ffc_apply(void)
{
	struct smb_charger *chg = READ_ONCE(ffc_chg);

	if (chg && chg->usb_icl_votable)
		rerun_election(chg->usb_icl_votable);
}

static ssize_t force_fast_charge_show(struct kobject *kobj,
				      struct kobj_attribute *attr, char *buf)
{
	return sprintf(buf, "%u\n", ffc_enabled ? 1 : 0);
}

static ssize_t force_fast_charge_store(struct kobject *kobj,
				       struct kobj_attribute *attr,
				       const char *buf, size_t count)
{
	unsigned int val;

	if (kstrtouint(buf, 0, &val) || val > 1)
		return -EINVAL;

	if (val == ffc_enabled)
		return count;

	WRITE_ONCE(ffc_enabled, val);
	ffc_apply();

	return count;
}

static ssize_t usb_charge_level_show(struct kobject *kobj,
				     struct kobj_attribute *attr, char *buf)
{
	return sprintf(buf, "%u\n", ffc_level_ma);
}

static ssize_t usb_charge_level_store(struct kobject *kobj,
				      struct kobj_attribute *attr,
				      const char *buf, size_t count)
{
	unsigned int val, i;

	if (kstrtouint(buf, 0, &val))
		return -EINVAL;

	for (i = 0; i < ARRAY_SIZE(ffc_levels_ma); i++) {
		if (val == ffc_levels_ma[i]) {
			WRITE_ONCE(ffc_level_ma, val);
			if (ffc_enabled)
				ffc_apply();
			return count;
		}
	}

	return -EINVAL;
}

static ssize_t fast_charge_levels_show(struct kobject *kobj,
				       struct kobj_attribute *attr, char *buf)
{
	ssize_t len = 0;
	unsigned int i;

	for (i = 0; i < ARRAY_SIZE(ffc_levels_ma); i++)
		len += sprintf(buf + len, "%u ", ffc_levels_ma[i]);
	len += sprintf(buf + len, "\n");

	return len;
}

static struct kobj_attribute force_fast_charge_attr =
	__ATTR(force_fast_charge, 0644, force_fast_charge_show,
	       force_fast_charge_store);

static struct kobj_attribute usb_charge_level_attr =
	__ATTR(usb_charge_level, 0644, usb_charge_level_show,
	       usb_charge_level_store);

static struct kobj_attribute fast_charge_levels_attr =
	__ATTR(fast_charge_levels, 0444, fast_charge_levels_show, NULL);

static struct attribute *ffc_attrs[] = {
	&force_fast_charge_attr.attr,
	&usb_charge_level_attr.attr,
	&fast_charge_levels_attr.attr,
	NULL,
};

static struct attribute_group ffc_attr_group = {
	.attrs = ffc_attrs,
};

void smblib_force_fast_charge_init(struct smb_charger *chg)
{
	WRITE_ONCE(ffc_chg, chg);

	if (ffc_kobj)
		return;

	ffc_kobj = kobject_create_and_add("fast_charge", kernel_kobj);
	if (!ffc_kobj) {
		pr_err("force fast charge: kobject create failed\n");
		return;
	}

	if (sysfs_create_group(ffc_kobj, &ffc_attr_group)) {
		pr_err("force fast charge: sysfs create failed\n");
		kobject_put(ffc_kobj);
		ffc_kobj = NULL;
	}
}

void smblib_force_fast_charge_exit(void)
{
	WRITE_ONCE(ffc_enabled, false);
	WRITE_ONCE(ffc_chg, NULL);

	if (ffc_kobj) {
		sysfs_remove_group(ffc_kobj, &ffc_attr_group);
		kobject_put(ffc_kobj);
		ffc_kobj = NULL;
	}
}
