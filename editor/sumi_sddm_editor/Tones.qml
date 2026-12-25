pragma Singleton

import QtQuick

/**
 * Minimaru: the single source of the editor's look (colours, spacing, geometry, type, motion).
 *
 * Neutral, slightly warm surfaces; teal only for interaction and emphasis. The window's frame is one liquid body
 * (LiquidSurface.qml) and controls are drops: pills and round corners. Whatever comes in goes out the same way, in the
 * same time (see "motion"). It follows the desktop's light or dark mode (the application palette that KDE, GNOME or
 * qt6ct set) with Minimaru or Minimaru Light; it does not follow other desktop themes. The login screen being edited
 * (the preview) has its own colours and is never restyled to match either.
 */
QtObject {
    readonly property SystemPalette system: SystemPalette {}
    readonly property bool dark: system.window.hslLightness < 0.5

    // ---- Minimaru: the theme's own colours (dark, light); the rest is derived from them ----------------------------
    readonly property color primary: dark ? "#90CECE" : "#256565"
    readonly property color primaryInk: dark ? "#0D0D0D" : "#FBFAF7"
    readonly property color mauve: dark ? "#CEB6DF" : "#654F74"
    readonly property color sand: dark ? "#CFBF9F" : "#695636"
    readonly property color ground: dark ? "#1A1A1A" : "#F3F1ED"
    readonly property color groundInk: dark ? "#E8E8E8" : "#23211E"

    // ---- surfaces --------------------------------------------------------------------------------------------------
    readonly property color appBackground: ground
    readonly property color chromeBackground: dark ? "#141414" : "#EBE8E2"
    readonly property color sidebarBackground: dark ? "#1E1E1D" : "#EEEBE5"
    readonly property color previewBackground: dark ? "#1C1C1B" : "#EDEAE4"
    readonly property color groupSurface: dark ? "#212120" : "#FBFAF7"
    readonly property color controlSurface: dark ? "#282827" : "#F8F6F2"
    readonly property color hoverSurface: dark ? "#31312F" : "#EAE7E0"
    readonly property color pressedSurface: dark ? "#3A3A3A" : "#DDDAD2"
    readonly property color selectedSurface: dark ? "#294040" : "#CCDFDB"
    readonly property color overlaySurface: dark ? "#212120" : "#FBFAF7"
    readonly property color disabledSurface: dark ? "#1E1E1D" : "#EEEBE5"
    /** The liquid body: title bar, sidebar, footer and preview are one surface, a step off the background. */
    readonly property color liquid: dark ? "#242423" : "#E6E3DC"
    readonly property color liquidRim: dark ? "#3A3A3A" : "#C7C5C0"
    /** Bands around the greeter render: black in both modes, like the screen it stands for. */
    readonly property color previewLetterbox: "#000000"
    /** Checkerboard behind a colour swatch with alpha (only where the setting accepts #aarrggbb). */
    readonly property color checkerLight: "#FFFFFF"
    readonly property color checkerDark: "#C7C5C0"
    /** Separation between a focus ring or a slider thumb and what it surrounds. */
    readonly property color separation: dark ? "#0D0D0D" : "#FBFAF7"

    // ---- content ---------------------------------------------------------------------------------------------------
    readonly property color textPrimary: groundInk
    readonly property color textSecondary: dark ? "#C2C1BE" : "#45433F"
    readonly property color textMuted: dark ? "#A8A8A8" : "#5B5954"
    readonly property color textDisabled: dark ? "#777770" : "#8F8D86"
    readonly property color textOnAccent: primaryInk

    // ---- borders ---------------------------------------------------------------------------------------------------
    readonly property color borderSubtle: dark ? "#2E2E2D" : "#E0DDD6"
    readonly property color borderDefault: dark ? "#3A3A3A" : "#C7C5C0"
    readonly property color controlBorder: dark ? "#7E7D75" : "#74736B"
    readonly property color borderHover: dark ? "#A8A8A8" : "#54524E"
    readonly property color focusRing: accent

    // ---- accent ----------------------------------------------------------------------------------------------------
    readonly property color accent: primary
    readonly property color accentHover: dark ? "#A9DEDE" : "#1D5454"
    readonly property color accentPressed: dark ? "#78B6B6" : "#164343"
    readonly property color modified: accent

    // ---- semantic (always paired with text or an icon) -------------------------------------------------------------
    readonly property color success: dark ? "#A6CFA0" : "#3A6136"
    readonly property color successSurface: dark ? "#1F2B1E" : "#E1EBDC"
    readonly property color warning: sand
    readonly property color warningSurface: dark ? "#2D2920" : "#F0E8D8"
    /** The theme's red (#B85C50, #9A463B), moved just enough to be read as text on every surface. */
    readonly property color error: dark ? "#E39A8F" : "#94402F"
    readonly property color errorSurface: dark ? "#33211F" : "#F5E1DC"
    readonly property color info: accent
    readonly property color infoSurface: dark ? "#1E2C2C" : "#DCE9E7"
    readonly property color transparent: "transparent"

    // ---- spacing (logical px; Qt applies the device pixel ratio) ---------------------------------------------------
    readonly property int space1: 4
    readonly property int space2: 8
    readonly property int space3: 12
    readonly property int space4: 16
    readonly property int space5: 20
    readonly property int space6: 24
    readonly property int space8: 32
    readonly property int space10: 40
    readonly property int space12: 48

    // ---- geometry --------------------------------------------------------------------------------------------------
    /** Small surfaces inside others: list rows, wells. */
    readonly property int cornerRadius: 10
    /** Buttons, fields, selectors and the bead: pills. */
    readonly property int controlRadius: Math.round(controlHeight / 2)
    readonly property int groupRadius: 20
    readonly property int overlayRadius: cornerRadius + space1
    /** Reach of the weld between two edges of the liquid body, and how far music lifts its upper edge. */
    readonly property int liquidSmoothing: 44
    readonly property int waveDepth: 26
    /** How far an edge bulges at the middle of its travel. */
    readonly property int swell: 36
    readonly property int stroke: 1
    readonly property int focusStroke: 2
    /** Gap between a control and its focus ring, so a accent-filled control keeps a dark separation. */
    readonly property int focusGap: 1
    readonly property int iconSize: 16
    readonly property int checkSize: 18
    readonly property int swatchSize: 24
    readonly property int sliderTrack: 4
    readonly property int sliderThumb: 16
    readonly property int sliderHitHeight: 32
        readonly property int markerSize: 6

    // ---- typography ------------------------------------------------------------------------------------------------
    /** Inter when present, else Noto Sans, else the desktop's font. Preferences, not dependencies. */
    readonly property var installedFamilies: Qt.fontFamilies()
    function firstFamily(candidates, fallback) {
        for (const family of candidates)
            if (installedFamilies.indexOf(family) >= 0) return family;
        return fallback;
    }
    readonly property font systemFont: Application.font
    readonly property string sans: firstFamily(["Inter", "Noto Sans"], systemFont.family)
    readonly property string mono: firstFamily(["JetBrains Mono", "Iosevka", "Iosevka Term"], "monospace")
    /** Follows a larger desktop font (10 pt ≈ 13.3 px is 1.0) but never shrinks the documented sizes. */
    readonly property real textScale: {
        const px = systemFont.pixelSize > 0 ? systemFont.pixelSize : systemFont.pointSize * 4 / 3;
        return Math.max(1, (px > 0 ? px : 13.333) / 13.333);
    }
    function px(size) { return Math.round(size * textScale); }
    readonly property int appTitleSize: px(15)
    readonly property int pageHeadingSize: px(28)
    readonly property int sectionHeadingSize: px(16)
    readonly property int groupHeadingSize: px(14)
    readonly property int bodySize: px(14)
    readonly property int helperSize: px(13)
    readonly property int metaSize: px(12)
    readonly property int monoSize: px(13)

    // ---- control sizes (grow with the text) ------------------------------------------------------------------------
    readonly property int controlHeight: Math.max(36, Math.round(bodySize * 2.57))
    readonly property int controlHeightLarge: Math.max(44, Math.round(bodySize * 3.14))
    readonly property int rowHeight: Math.max(44, Math.round(bodySize * 3.14))
    readonly property int navHeight: Math.max(36, Math.round(bodySize * 2.57))
    readonly property int titleBarHeight: Math.max(48, controlHeight + space3)
    readonly property int footerHeight: Math.max(44, controlHeight + space2)

    // ---- layout ----------------------------------------------------------------------------------------------------
    readonly property int sidebarWidth: px(224)
    readonly property int contentMinWidth: 440
    readonly property int contentMaxWidth: 760
    readonly property int previewMinWidth: 400
    readonly property int previewMaxWidth: 520
    readonly property int contentPadding: 32
    readonly property int contentPaddingCompact: 16

    // ---- motion ----------------------------------------------------------------------------------------------------
    property bool reduceMotion: false
    readonly property bool systemReducesMotion: {
        const preference = Application.styleHints?.accessibility?.motionPreference;
        return preference !== undefined && preference === Qt.ReducedMotion;
    }
    readonly property bool motion: !reduceMotion && !systemReducesMotion
    readonly property int hoverDuration: motion ? 100 : 0
    readonly property int overlayDuration: motion ? 200 : 0
    /** Panels, the bead and the window itself. */
    readonly property int flowDuration: motion ? 340 : 0
    readonly property int previewDuration: motion ? 150 : 0
    /** Kept for callers and tests that only ask whether motion is on. */
    readonly property int duration: previewDuration
    readonly property int easing: Easing.OutCubic
    /** For whatever enters and leaves: it reads the same backwards, so leaving is entering in reverse. */
    readonly property int flowEasing: Easing.InOutCubic
}
