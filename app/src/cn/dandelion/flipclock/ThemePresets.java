package cn.dandelion.flipclock;

/**
 * 内置预设配色主题。所有键均为固定常量，直接输出给页面 /clock.json。
 */
public final class ThemePresets {
    public static final String[] NAMES = {
            "冰蓝冷光（默认）",
            "纯白冷光",
            "暖橙复古",
            "荧光绿终端",
            "红字夜光",
            "青碧湖光"
    };

    private static final String[][] COLORS = {
            // bg, card, flap, digit, glow, colon, top, week, date, lunar, status, statusKey
            {"#05080c", "#131b24", "#16202b", "#eaf3ff", "rgba(120,190,255,0.20)", "#eaf3ff", "#eaf3ff", "#7f97ab", "#7f97ab", "#eaf3ff", "#45606f", "#6f93a8"},
            {"#04070b", "#101821", "#141d27", "#ffffff", "none", "#ffffff", "#ffffff", "#8a97a5", "#8a97a5", "#ffffff", "#4c5866", "#7d8fa3"},
            {"#120a04", "#241509", "#2c1a0c", "#ffb347", "rgba(255,150,40,0.25)", "#ffb347", "#ffd479", "#b98a52", "#b98a52", "#ffd479", "#6b4b2a", "#a87d48"},
            {"#000000", "#0a140a", "#0e1a0e", "#39ff14", "rgba(60,255,60,0.25)", "#39ff14", "#5fd35f", "#3f8f42", "#3f8f42", "#b6ff3d", "#27502b", "#4ea354"},
            {"#0a0203", "#1c0a0d", "#240d11", "#ff5c5c", "rgba(255,80,80,0.22)", "#ff5c5c", "#c96a6a", "#9a5054", "#9a5054", "#ffb0b0", "#5e2d30", "#9e5256"},
            {"#041012", "#0a1f24", "#0e2a30", "#5ef2d6", "rgba(94,242,214,0.22)", "#5ef2d6", "#5ef2d6", "#6ea8a8", "#6ea8a8", "#5ef2d6", "#356668", "#5ea8a4"}
    };

    private static final String[] KEYS = {
            "bg", "card", "flap", "digit", "glow", "colon", "top", "week", "date", "lunar", "status", "statusKey"
    };

    private ThemePresets() {
    }

    public static String themeJson(int index) {
        if (index < 0 || index >= COLORS.length) index = 0;
        StringBuilder sb = new StringBuilder();
        sb.append("{\"colors\":{");
        String[] row = COLORS[index];
        for (int i = 0; i < KEYS.length; i++) {
            if (i > 0) sb.append(',');
            sb.append('"').append(KEYS[i]).append("\":\"").append(row[i]).append('"');
        }
        sb.append("},\"sizes\":{\"digit\":24.3,\"top\":8.0,\"lunar\":6.4,\"status\":1.25}}");
        return sb.toString();
    }
}
