package com.family.ordering;

/** 2×1 紧凑卡片：一行统计 + 两个快捷按钮。 */
public final class OrderWidgetCompact extends OrderWidget {
    @Override
    protected int layoutRes() {
        return R.layout.widget_card_compact;
    }
}
