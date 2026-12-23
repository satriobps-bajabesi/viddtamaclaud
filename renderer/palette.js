// Calm, sunlit, warm Indonesian storybook palette (non-neon, airy, high readability)
(function (global) {
  "use strict";

  const PALETTE = {
    outline: "#2F3437",
    outlineSoft: "#464D52",
    shadow: "rgba(44, 52, 58, 0.14)",

    // Skin tones (warm natural Indonesian)
    skinAdit: "#DDA982",
    skinPadil: "#E2B28E",
    skinRT: "#D29A74",
    skinRW: "#CFA07E",
    skinIbu1: "#E4B896",
    skinIbu2: "#DDA986",
    skinShade: "rgba(130, 78, 48, 0.18)",

    // Character outfits (distinct yet harmonious muted tones)
    aditShirt: "#4B9A5D",
    aditShirtDark: "#397947",
    aditPants: "#4D5761",

    padilJacket: "#3D5A73",
    padilJacketDark: "#2D4457",
    padilTee: "#F3EEE4",
    padilPants: "#A79173",
    padilLanyard: "#C97D5E",

    rtBatik: "#9B6A4A",
    rtBatikMotif: "#C79E7C",
    rtPants: "#495057",

    rwKoko: "#EFEAE0",
    rwTrim: "#75907E",
    rwSarung: "#4E5F6E",

    ibu1Hijab: "#7D9E88",
    ibu1Top: "#9AB4A2",
    ibu2Hijab: "#C68A90",
    ibu2Top: "#D9A9AD",

    ojolJacket: "#5F936F",
    ojolHelmet: "#4B7658",

    // Scene 1: Kolam Galatama (soft morning outdoor)
    skyTop: "#B4D9EE",
    skyMid: "#D8ECF4",
    skyHorizon: "#EFF4EE",
    cloud: "rgba(255, 253, 248, 0.90)",
    treeBack: "#94B3A0",
    treeFront: "#769882",
    grassBank: "#90AE7B",
    grassLight: "#A6C28E",
    pondTop: "#6297A1",
    pondBottom: "#41717E",
    deckBase: "#C7BEB0",
    deckPlank: "#B4A999",
    deckEdge: "#8E8374",
    roofColors: ["#C48164", "#6D98A3", "#D1AE72", "#7CA086"],
    bamboo: "#B89A6F",

    // Scene 2: Balai RW 08 (bright warm interior)
    wallCream: "#F4EFE3",
    wallWainscot: "#D8E1D3",
    wallTrim: "#B38E6B",
    floorTileA: "#ECE6DA",
    floorTileB: "#E2DBCC",
    tableTop: "#C5A078",
    tableCloth: "#EAE4D8",
    tableClothEdge: "#7F9986",
    windowSky: "#CEE6F2",
    boardCork: "#C79C71",
    mistSage: "rgba(148, 174, 114, 0.42)",
    mistStroke: "rgba(116, 144, 86, 0.58)",

    // Scene 3: Teras Rumah Pak RT (golden morning porch)
    porchSkyTop: "#DCECF5",
    porchSkyBot: "#F7E6D1",
    facadeCream: "#F3EBD8",
    facadeTrim: "#C5B49A",
    doorSage: "#78947D",
    doorDark: "#5E7763",
    porchFloor: "#DDD3C2",
    bougenville: "#C98388",
    potClay: "#BA7B5E",

    // Props
    kresek: "#383E43",
    kresekShine: "#565E66",
    paper: "#FBF8F1",
    stampRed: "#BC4B45",
    stickerYellow: "#F0C85D",
    stickerInk: "#352F22",
    folderRed: "#B95A52",
    bottleAmber: "#C78B4C",
    drillRed: "#C9594D",
    drillDark: "#454B50",
    gold: "#E8C15D",
    catOrange: "#DF9B57",
    catStripe: "#B37035",
    catCream: "#F6E9D2",
    fishBody: "#8FA16E",
    fishBelly: "#D8C890",

    // Subtitle dock
    subBg: "rgba(38, 45, 52, 0.84)",
    subText: "#F8F6F1",
    subActive: "#FFD97D",
    subBorder: "rgba(255, 255, 255, 0.14)",
  };

  const FONT_BODY = '"NunitoStory", "Liberation Sans", "DejaVu Sans", sans-serif';
  const FONT_DISPLAY = '"FredokaStory", "NunitoStory", "Liberation Sans", "DejaVu Sans", sans-serif';

  function clamp(v, lo, hi) {
    return Math.max(lo, Math.min(hi, v));
  }

  function lerp(a, b, t) {
    return a + (b - a) * t;
  }

  function easeOutCubic(t) {
    const x = clamp(t, 0, 1);
    return 1 - Math.pow(1 - x, 3);
  }

  function easeInOutCubic(t) {
    const x = clamp(t, 0, 1);
    return x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2;
  }

  function easeOutBack(t) {
    const x = clamp(t, 0, 1);
    const c1 = 1.70158;
    const c3 = c1 + 1;
    return 1 + c3 * Math.pow(x - 1, 3) + c1 * Math.pow(x - 1, 2);
  }

  function roundRect(ctx, x, y, w, h, r) {
    const rad = Math.min(r, w / 2, h / 2);
    ctx.beginPath();
    ctx.moveTo(x + rad, y);
    ctx.arcTo(x + w, y, x + w, y + h, rad);
    ctx.arcTo(x + w, y + h, x, y + h, rad);
    ctx.arcTo(x, y + h, x, y, rad);
    ctx.arcTo(x, y, x + w, y, rad);
    ctx.closePath();
  }

  function drawShadow(ctx, cx, cy, rx, ry, alpha) {
    ctx.save();
    ctx.fillStyle = alpha != null ? `rgba(44, 52, 58, ${alpha})` : PALETTE.shadow;
    ctx.beginPath();
    ctx.ellipse(cx, cy, rx, ry, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  function drawCloud(ctx, x, y, s) {
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    ctx.fillStyle = PALETTE.cloud;
    ctx.beginPath();
    ctx.arc(0, 0, 26, 0, Math.PI * 2);
    ctx.arc(28, -8, 32, 0, Math.PI * 2);
    ctx.arc(62, -2, 27, 0, Math.PI * 2);
    ctx.arc(84, 8, 20, 0, Math.PI * 2);
    ctx.arc(-20, 8, 18, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  function drawPill(ctx, text, cx, cy, opts) {
    opts = opts || {};
    const font = opts.font || `700 ${opts.fontSize || 18}px ${FONT_BODY}`;
    const px = opts.px != null ? opts.px : 14;
    const h = opts.height || 34;
    ctx.save();
    ctx.font = font;
    const tw = ctx.measureText(text).width;
    const w = opts.minWidth ? Math.max(opts.minWidth, tw + px * 2) : tw + px * 2;
    roundRect(ctx, cx - w / 2, cy - h / 2, w, h, h / 2);
    ctx.fillStyle = opts.bg || "rgba(47, 52, 55, 0.80)";
    ctx.fill();
    if (opts.stroke) {
      ctx.strokeStyle = opts.stroke;
      ctx.lineWidth = opts.lineWidth || 2;
      ctx.stroke();
    }
    ctx.fillStyle = opts.fg || "#F8F6F1";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(text, cx, cy + 1);
    ctx.restore();
  }

  global.STORY = global.STORY || {};
  global.STORY.PALETTE = PALETTE;
  global.STORY.FONT_BODY = FONT_BODY;
  global.STORY.FONT_DISPLAY = FONT_DISPLAY;
  global.STORY.clamp = clamp;
  global.STORY.lerp = lerp;
  global.STORY.easeOutCubic = easeOutCubic;
  global.STORY.easeInOutCubic = easeInOutCubic;
  global.STORY.easeOutBack = easeOutBack;
  global.STORY.roundRect = roundRect;
  global.STORY.drawShadow = drawShadow;
  global.STORY.drawCloud = drawCloud;
  global.STORY.drawPill = drawPill;
})(window);
