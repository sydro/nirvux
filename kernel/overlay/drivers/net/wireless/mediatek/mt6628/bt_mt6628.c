// SPDX-License-Identifier: GPL-2.0
/* Bluetooth HCI transport on the MT6628 WMT/STP UART channel. */

#include <linux/module.h>
#include <linux/slab.h>
#include <net/bluetooth/bluetooth.h>
#include <net/bluetooth/hci_core.h>

#include "mt6628.h"

static struct hci_dev *mt6628_hdev;

static void mt6628_bt_receive(void *priv, const u8 *data, size_t len)
{
	struct hci_dev *hdev = priv;
	struct sk_buff *skb;
	u8 type;

	if (len < 2)
		return;
	type = data[0];
	if (type != HCI_EVENT_PKT && type != HCI_ACLDATA_PKT &&
	    type != HCI_SCODATA_PKT && type != HCI_ISODATA_PKT)
		return;
	skb = bt_skb_alloc(len - 1, GFP_ATOMIC);
	if (!skb)
		return;
	skb_put_data(skb, data + 1, len - 1);
	hci_skb_pkt_type(skb) = type;
	hdev->stat.byte_rx += len;
	hci_recv_frame(hdev, skb);
}

static int mt6628_bt_open(struct hci_dev *hdev)
{
	int ret;

	ret = mt6628_wmt_bt_register_rx(mt6628_bt_receive, hdev);
	if (ret)
		return ret;
	ret = mt6628_wmt_bt_on();
	if (ret)
		mt6628_wmt_bt_unregister_rx(hdev);
	return ret;
}

static int mt6628_bt_close(struct hci_dev *hdev)
{
	mt6628_wmt_bt_off();
	mt6628_wmt_bt_unregister_rx(hdev);
	return 0;
}

static int mt6628_bt_send(struct hci_dev *hdev, struct sk_buff *skb)
{
	u8 *packet, type;
	int ret;

	type = hci_skb_pkt_type(skb);
	switch (type) {
	case HCI_COMMAND_PKT:
		hdev->stat.cmd_tx++;
		break;
	case HCI_ACLDATA_PKT:
		hdev->stat.acl_tx++;
		break;
	case HCI_SCODATA_PKT:
		hdev->stat.sco_tx++;
		break;
	default:
		return -EILSEQ;
	}
	if (skb->len + 1 > 0xfff)
		return -EMSGSIZE;
	packet = kmalloc(skb->len + 1, GFP_KERNEL);
	if (!packet)
		return -ENOMEM;
	packet[0] = type;
	memcpy(packet + 1, skb->data, skb->len);
	ret = mt6628_wmt_bt_send(packet, skb->len + 1);
	kfree(packet);
	if (ret)
		return ret;
	hdev->stat.byte_tx += skb->len + 1;
	kfree_skb(skb);
	return 0;
}

static int __init mt6628_bt_init(void)
{
	struct hci_dev *hdev;
	int ret;

	hdev = hci_alloc_dev();
	if (!hdev)
		return -ENOMEM;
	hdev->bus = HCI_UART;
	hdev->manufacturer = 70;
	hci_set_quirk(hdev, HCI_QUIRK_BROKEN_LOCAL_EXT_FEATURES_PAGE_2);
	hdev->open = mt6628_bt_open;
	hdev->close = mt6628_bt_close;
	hdev->send = mt6628_bt_send;
	ret = hci_register_dev(hdev);
	if (ret) {
		hci_free_dev(hdev);
		return ret;
	}
	mt6628_hdev = hdev;
	return 0;
}

static void __exit mt6628_bt_exit(void)
{
	hci_unregister_dev(mt6628_hdev);
	hci_free_dev(mt6628_hdev);
}

module_init(mt6628_bt_init);
module_exit(mt6628_bt_exit);

MODULE_AUTHOR("Lenovo B8000-F Linux port contributors");
MODULE_DESCRIPTION("MediaTek MT6628 Bluetooth HCI over WMT/STP");
MODULE_LICENSE("GPL");
