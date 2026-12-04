package com.family.ordering;

/** 4×2 宽屏卡片：三个独立数字块 + 两个快捷按钮。 */
public final class OrderWidgetWide extends OrderWidget {
    @Override
    protected int layoutRes() {
        return R.layout.widget_card_wide;
    }
}
