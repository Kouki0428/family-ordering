package com.family.ordering;

/** 1×1 迷你卡片：只显示待认领数量，点卡片进报餐页。 */
public final class OrderWidgetMini extends OrderWidget {
    @Override
    protected int layoutRes() {
        return R.layout.widget_card_mini;
    }
}
