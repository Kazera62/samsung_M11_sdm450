/*
 * Dynamic Fsync: skip fsync-style syncing while the screen is on and
 * flush all outstanding data when the screen turns off or on reboot.
 */
#ifndef _LINUX_DYN_SYNC_CNTRL_H
#define _LINUX_DYN_SYNC_CNTRL_H

#include <linux/types.h>

#ifdef CONFIG_DYNAMIC_FSYNC
extern bool dyn_fsync_active;
extern bool dyn_fsync_suspended;

/* True when a sync request from userspace may be skipped. */
static inline bool dyn_fsync_skip(void)
{
	return READ_ONCE(dyn_fsync_active) && !READ_ONCE(dyn_fsync_suspended);
}
#else
static inline bool dyn_fsync_skip(void)
{
	return false;
}
#endif

#endif /* _LINUX_DYN_SYNC_CNTRL_H */
