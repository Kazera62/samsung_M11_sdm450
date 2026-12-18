/*
 * Dynamic Fsync control, version 2.0
 *
 * While the screen is on, fsync() and sync_file_range() return immediately
 * and leave writeback to the regular kernel flusher threads. When the screen
 * turns off, and on reboot or halt, all outstanding data is flushed.
 *
 * Based on the dynamic fsync idea by Paul Reioux (faux123). The power suspend
 * trigger of the original is replaced by the framebuffer blank notifier.
 *
 * Sysfs directory: /sys/kernel/dyn_fsync/
 */

#include <linux/module.h>
#include <linux/init.h>
#include <linux/kobject.h>
#include <linux/sysfs.h>
#include <linux/fb.h>
#include <linux/notifier.h>
#include <linux/reboot.h>
#include <linux/syscalls.h>
#include <linux/workqueue.h>
#include <linux/dyn_sync_cntrl.h>

#define DYN_FSYNC_VERSION_MAJOR 2
#define DYN_FSYNC_VERSION_MINOR 0

bool dyn_fsync_active __read_mostly = true;
bool dyn_fsync_suspended __read_mostly;

static struct kobject *dyn_fsync_kobj;
static struct work_struct dyn_fsync_flush_work;

static void dyn_fsync_flush(struct work_struct *work)
{
	if (READ_ONCE(dyn_fsync_active))
		sys_sync();
}

static ssize_t dyn_fsync_active_show(struct kobject *kobj,
				     struct kobj_attribute *attr, char *buf)
{
	return sprintf(buf, "%u\n", dyn_fsync_active ? 1 : 0);
}

static ssize_t dyn_fsync_active_store(struct kobject *kobj,
				      struct kobj_attribute *attr,
				      const char *buf, size_t count)
{
	unsigned int val;

	if (kstrtouint(buf, 0, &val) || val > 1)
		return -EINVAL;

	if (val == dyn_fsync_active)
		return count;

	/* Flush what was left unsynced before turning the feature off. */
	if (!val)
		sys_sync();

	WRITE_ONCE(dyn_fsync_active, val);
	pr_info("dyn_fsync: %s\n", val ? "enabled" : "disabled");

	return count;
}

static ssize_t dyn_fsync_version_show(struct kobject *kobj,
				      struct kobj_attribute *attr, char *buf)
{
	return sprintf(buf, "version: %u.%u\n", DYN_FSYNC_VERSION_MAJOR,
		       DYN_FSYNC_VERSION_MINOR);
}

static ssize_t dyn_fsync_suspend_show(struct kobject *kobj,
				      struct kobj_attribute *attr, char *buf)
{
	return sprintf(buf, "suspended: %u\n", dyn_fsync_suspended ? 1 : 0);
}

static struct kobj_attribute dyn_fsync_active_attr =
	__ATTR(Dyn_fsync_active, 0644, dyn_fsync_active_show,
	       dyn_fsync_active_store);

static struct kobj_attribute dyn_fsync_version_attr =
	__ATTR(dyn_fsync_version, 0444, dyn_fsync_version_show, NULL);

static struct kobj_attribute dyn_fsync_suspend_attr =
	__ATTR(dyn_fsync_suspend, 0444, dyn_fsync_suspend_show, NULL);

static struct attribute *dyn_fsync_attrs[] = {
	&dyn_fsync_active_attr.attr,
	&dyn_fsync_version_attr.attr,
	&dyn_fsync_suspend_attr.attr,
	NULL,
};

static struct attribute_group dyn_fsync_attr_group = {
	.attrs = dyn_fsync_attrs,
};

static int dyn_fsync_fb_notify(struct notifier_block *nb,
			       unsigned long event, void *data)
{
	struct fb_event *evdata = data;
	int *blank;

	if (event != FB_EVENT_BLANK || !evdata || !evdata->data ||
	    !evdata->info || evdata->info->node != 0)
		return NOTIFY_OK;

	blank = evdata->data;
	if (*blank == FB_BLANK_UNBLANK) {
		WRITE_ONCE(dyn_fsync_suspended, false);
	} else {
		WRITE_ONCE(dyn_fsync_suspended, true);
		schedule_work(&dyn_fsync_flush_work);
	}

	return NOTIFY_OK;
}

static struct notifier_block dyn_fsync_fb_nb = {
	.notifier_call = dyn_fsync_fb_notify,
};

static int dyn_fsync_reboot_notify(struct notifier_block *nb,
				   unsigned long code, void *unused)
{
	if (READ_ONCE(dyn_fsync_active))
		sys_sync();

	return NOTIFY_DONE;
}

static struct notifier_block dyn_fsync_reboot_nb = {
	.notifier_call = dyn_fsync_reboot_notify,
};

static int __init dyn_fsync_init(void)
{
	int ret;

	INIT_WORK(&dyn_fsync_flush_work, dyn_fsync_flush);

	dyn_fsync_kobj = kobject_create_and_add("dyn_fsync", kernel_kobj);
	if (!dyn_fsync_kobj) {
		pr_err("dyn_fsync: kobject create failed\n");
		return -ENOMEM;
	}

	ret = sysfs_create_group(dyn_fsync_kobj, &dyn_fsync_attr_group);
	if (ret) {
		pr_err("dyn_fsync: sysfs create failed\n");
		kobject_put(dyn_fsync_kobj);
		return ret;
	}

	fb_register_client(&dyn_fsync_fb_nb);
	register_reboot_notifier(&dyn_fsync_reboot_nb);

	pr_info("dyn_fsync: version %u.%u\n", DYN_FSYNC_VERSION_MAJOR,
		DYN_FSYNC_VERSION_MINOR);

	return 0;
}
late_initcall(dyn_fsync_init);
