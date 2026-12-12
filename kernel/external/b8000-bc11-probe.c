// SPDX-License-Identifier: GPL-2.0
/* One-shot RAM-only MT6320 / MT6589 charger-source detection experiment. */
#include <linux/delay.h>
#include <linux/device.h>
#include <linux/io.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/regmap.h>
#include <linux/usb/gadget.h>

#define PMIC_CHR18 0x0024
#define PMIC_CHR19 0x0026
#define PHY_BASE 0x11220800
#define PHY_SIZE 0x100
#define PHY_ACR6 0x18
#define PHY_ACR3 0x1c
#define PHY_LINE 0x76
#define BC11_SWITCH BIT(23)
#define BIST_ENABLE BIT(12)
#define DM_PULLDOWN BIT(10)

static bool detect;
module_param(detect, bool, 0444);
MODULE_PARM_DESC(detect, "Run the legacy BC1.1 detector once on module load");

static struct device *pwrap;
static void __iomem *phy;
static struct regmap *map;

static int pmic_bits(unsigned int reg, unsigned int mask, unsigned int value)
{
	return regmap_update_bits(map, reg, mask, value);
}

static void phy_bits(unsigned int reg, u32 mask, u32 value)
{
	u32 old = readl(phy + reg);
	writel((old & ~mask) | (value & mask), phy + reg);
}

static int run_detector(unsigned int pmic18_before, unsigned int pmic19_before,
			u32 acr6_before, u32 acr3_before)
{
	unsigned int cmp_a = 0, cmp_c = 0;
	u16 line_b = 0;
	const char *type = "UNKNOWN";
	int ret;

	/* Android 4.2 MT6320 BC1.1 sequence, using the running Linux PMIC regmap. */
	phy_bits(PHY_ACR6, BC11_SWITCH, BC11_SWITCH);
	ret = pmic_bits(PMIC_CHR18, 0x000f, 0x0003);
	if (ret)
		goto restore;
	ret = pmic_bits(PMIC_CHR19, 0x00ff, 0x0080);
	if (ret)
		goto restore;

	/* Step A: source on D+, pull-down on D-, compare. */
	phy_bits(PHY_ACR3, BIST_ENABLE | DM_PULLDOWN, BIST_ENABLE);
	ret = pmic_bits(PMIC_CHR18, 0x000c, 0x0008);
	if (ret)
		goto restore;
	ret = pmic_bits(PMIC_CHR19, 0x001e, 0x000a);
	if (ret)
		goto restore;
	msleep(100);
	ret = regmap_read(map, PMIC_CHR18, &cmp_a);
	if (ret)
		goto restore;
	cmp_a = !!(cmp_a & BIT(7));
	ret = pmic_bits(PMIC_CHR18, 0x000c, 0);
	if (ret)
		goto restore;
	ret = pmic_bits(PMIC_CHR19, 0x001e, 0);
	if (ret)
		goto restore;
	msleep(50);

	if (cmp_a) {
		/* Step B distinguishes dedicated charger from charging host. */
		ret = pmic_bits(PMIC_CHR19, 0x0060, 0x0040);
		if (ret)
			goto restore;
		msleep(80);
		line_b = readw(phy + PHY_LINE);
		type = (line_b & BIT(7)) ? "STANDARD_CHARGER" : "CHARGING_HOST";
	} else {
		/* Step C distinguishes nonstandard adapter from a PC host. */
		ret = pmic_bits(PMIC_CHR19, 0x0066, 0x0022);
		if (ret)
			goto restore;
		msleep(80);
		ret = regmap_read(map, PMIC_CHR18, &cmp_c);
		if (ret)
			goto restore;
		cmp_c = !!(cmp_c & BIT(7));
		type = cmp_c ? "NONSTANDARD_CHARGER" : "STANDARD_HOST";
	}

	pr_info("B8000_BC11_RESULT type=%s cmp_a=%u line_b=%04x cmp_c=%u\n",
		type, cmp_a, line_b, cmp_c);

restore:
	/* Restore only fields touched by the test, including the USB data path. */
	pmic_bits(PMIC_CHR18, 0x000f, pmic18_before);
	pmic_bits(PMIC_CHR19, 0x00ff, pmic19_before);
	phy_bits(PHY_ACR3, BIST_ENABLE | DM_PULLDOWN, acr3_before);
	phy_bits(PHY_ACR6, BC11_SWITCH, acr6_before);
	pr_info("B8000_BC11_DONE ret=%d pmic18=%04x pmic19=%04x acr6=%08x acr3=%08x\n",
		ret, pmic18_before, pmic19_before, acr6_before, acr3_before);
	return ret;
}

static int __init bc11_probe_init(void)
{
	unsigned int pmic18, pmic19;
	u32 acr6, acr3;
	int ret;

	pwrap = bus_find_device_by_name(&platform_bus_type, NULL,
					"1000f000.pwrap");
	if (!pwrap)
		return -ENODEV;
	map = dev_get_regmap(pwrap, NULL);
	if (!map) {
		ret = -ENODEV;
		goto put_pwrap;
	}
	phy = ioremap(PHY_BASE, PHY_SIZE);
	if (!phy) {
		ret = -ENOMEM;
		goto put_pwrap;
	}
	ret = regmap_read(map, PMIC_CHR18, &pmic18);
	if (ret)
		goto unmap;
	ret = regmap_read(map, PMIC_CHR19, &pmic19);
	if (ret)
		goto unmap;
	acr6 = readl(phy + PHY_ACR6);
	acr3 = readl(phy + PHY_ACR3);
	pr_info("B8000_BC11_BEFORE pmic18=%04x pmic19=%04x acr6=%08x acr3=%08x line=%04x\n",
		pmic18, pmic19, acr6, acr3, readw(phy + PHY_LINE));
	if (!detect)
		return 0;
	ret = run_detector(pmic18, pmic19, acr6, acr3);
	if (!ret)
		return 0;
unmap:
	iounmap(phy);
put_pwrap:
	put_device(pwrap);
	return ret;
}

static void __exit bc11_probe_exit(void)
{
	iounmap(phy);
	put_device(pwrap);
}

module_init(bc11_probe_init);
module_exit(bc11_probe_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("RAM-only Lenovo B8000 MT6320 BC1.1 charger detector probe");
