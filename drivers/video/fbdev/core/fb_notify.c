/*
 *  linux/drivers/video/fb_notify.c
 *
 *  Copyright (C) 2006 Antonino Daplas <adaplas@pol.net>
 *
 *	2001 - Documented with DocBook
 *	- Brad Douglas <brad@neruo.com>
 *
 * This file is subject to the terms and conditions of the GNU General Public
 * License.  See the file COPYING in the main directory of this archive
 * for more details.
 */
#include <linux/fb.h>
#include <linux/notifier.h>
#include <linux/export.h>

static BLOCKING_NOTIFIER_HEAD(fb_notifier_list);

struct fb_nb_rec {
	struct notifier_block *nb;
	int (*call)(struct notifier_block *, unsigned long, void *);
	void *caller;
	bool removed;
};
static struct fb_nb_rec fb_nb_recs[32];
static int fb_nb_nrecs;
static int fb_nb_dumps;

static void fb_nb_dump(void)
{
	int i;

	if (fb_nb_dumps >= 4)
		return;
	fb_nb_dumps++;
	for (i = 0; i < fb_nb_nrecs; i++) {
		struct fb_nb_rec *r = &fb_nb_recs[i];

		pr_info("fb-nb: rec%d nb=%px call=%pS now=%px%s by %pS\n", i,
			r->nb, r->call, READ_ONCE(r->nb->notifier_call),
			r->removed ? " REMOVED" : "", r->caller);
	}
}

/**
 *	fb_register_client - register a client notifier
 *	@nb: notifier block to callback on events
 */
int fb_register_client(struct notifier_block *nb)
{
	if (fb_nb_nrecs < ARRAY_SIZE(fb_nb_recs)) {
		struct fb_nb_rec *r = &fb_nb_recs[fb_nb_nrecs++];

		r->nb = nb;
		r->call = nb->notifier_call;
		r->caller = __builtin_return_address(0);
		r->removed = false;
	}
	return blocking_notifier_chain_register(&fb_notifier_list, nb);
}
EXPORT_SYMBOL(fb_register_client);

/**
 *	fb_unregister_client - unregister a client notifier
 *	@nb: notifier block to callback on events
 */
int fb_unregister_client(struct notifier_block *nb)
{
	{
		int i;

		for (i = 0; i < fb_nb_nrecs; i++)
			if (fb_nb_recs[i].nb == nb)
				fb_nb_recs[i].removed = true;
	}
	return blocking_notifier_chain_unregister(&fb_notifier_list, nb);
}
EXPORT_SYMBOL(fb_unregister_client);

/**
 * fb_notifier_call_chain - notify clients of fb_events
 *
 */
int fb_notifier_call_chain(unsigned long val, void *v)
{
	if (val == 0x10)
		fb_nb_dump();
	return blocking_notifier_call_chain(&fb_notifier_list, val, v);
}
EXPORT_SYMBOL_GPL(fb_notifier_call_chain);
