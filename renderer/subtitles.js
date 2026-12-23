// Zero-jump fixed-geometry subtitle dock (constant height, constant baselines, color-only active highlight)
(function (global) {
  "use strict";
  const { PALETTE, FONT_BODY, roundRect, clamp } = global.STORY;

  const MAX_CHARS_PER_LINE = 30;
  const MAX_LINES = 2;

  // Dock geometry locked in 720x1280 logical space
  const DOCK = {
    x: 32,
    y: 1052,
    w: 656,
    h: 162,
    r: 22,
    badgeX: 52,
    badgeY: 1034,
    badgeH: 36,
    fontSize: 30,
    lineHeight: 42,
    // Fixed baselines for 2 lines (never shift when chunk has 1 or 2 lines!)
    line1Y: 1112,
    line2Y: 1156,
  };

  function paginateSegment(seg) {
    if (seg._pages) return seg._pages;
    const words = seg.word_timings && seg.word_timings.length
      ? seg.word_timings
      : seg.text.split(/\s+/).filter(Boolean).map((t, i, arr) => ({
          text: t,
          start_ms: (i / arr.length) * (seg.duration_ms || 2000),
          end_ms: ((i + 1) / arr.length) * (seg.duration_ms || 2000),
        }));

    // Build balanced lines <= MAX_CHARS_PER_LINE
    const lines = [];
    let cur = [];
    let curLen = 0;
    for (let i = 0; i < words.length; i++) {
      const w = words[i];
      const add = cur.length === 0 ? w.text.length : w.text.length + 1;
      if (cur.length > 0 && curLen + add > MAX_CHARS_PER_LINE) {
        lines.push(cur);
        cur = [w];
        curLen = w.text.length;
      } else {
        cur.push(w);
        curLen += add;
      }
    }
    if (cur.length > 0) lines.push(cur);

    // Group lines strictly into pages of MAX_LINES (<= 2)
    const pages = [];
    for (let i = 0; i < lines.length; i += MAX_LINES) {
      const pgLines = lines.slice(i, i + MAX_LINES);
      const firstWord = pgLines[0][0];
      const lastLine = pgLines[pgLines.length - 1];
      const lastWord = lastLine[lastLine.length - 1];
      pages.push({
        lines: pgLines,
        start_ms: firstWord.start_ms,
        end_ms: lastWord.end_ms,
      });
    }
    seg._pages = pages;
    return pages;
  }

  function drawLineColorHighlighted(ctx, words, centerX, baselineY, relMs, fontStr) {
    ctx.font = fontStr;
    ctx.textBaseline = "middle";
    ctx.textAlign = "left";
    const spaceW = ctx.measureText(" ").width;

    // Pre-measure exact total width once with identical font weight (ZERO width shift!)
    let totalW = 0;
    const widths = words.map((w, idx) => {
      const ww = ctx.measureText(w.text).width;
      totalW += ww + (idx > 0 ? spaceW : 0);
      return ww;
    });

    let curX = centerX - totalW / 2;
    for (let i = 0; i < words.length; i++) {
      const w = words[i];
      const isSpoken = relMs >= w.start_ms - 18 && relMs <= w.end_ms + 30;
      ctx.fillStyle = isSpoken ? PALETTE.subActive : PALETTE.subText;
      ctx.fillText(w.text, curX, baselineY);
      curX += widths[i] + spaceW;
    }
  }

  function drawSubtitles(ctx, seg, tMs) {
    if (!seg) return;
    const segStart = seg.start_ms;
    const segEnd = seg.end_ms;
    const holdEnd = segEnd + Math.min(180, seg.pause_after_ms || 0);
    if (tMs < segStart - 60 || tMs > holdEnd) return;

    const fadeIn = clamp((tMs - (segStart - 60)) / 110, 0, 1);
    const fadeOut = tMs > segEnd ? clamp(1 - (tMs - segEnd) / Math.max(1, holdEnd - segEnd), 0, 1) : 1;
    const dockAlpha = fadeIn * fadeOut;

    const pages = paginateSegment(seg);
    if (!pages.length) return;
    const relMs = clamp(tMs - segStart, 0, seg.duration_ms || 1);

    let activePage = pages[0];
    for (let i = 0; i < pages.length; i++) {
      if (relMs >= pages[i].start_ms - 25) activePage = pages[i];
    }

    const pageAlpha = clamp((relMs - (activePage.start_ms - 25)) / 95, 0.25, 1);
    const fontStr = `800 ${DOCK.fontSize}px ${FONT_BODY}`;

    ctx.save();
    ctx.globalAlpha = dockAlpha;

    // Dock container (fixed size always!)
    roundRect(ctx, DOCK.x, DOCK.y, DOCK.w, DOCK.h, DOCK.r);
    ctx.fillStyle = PALETTE.subBg;
    ctx.fill();
    ctx.strokeStyle = PALETTE.subBorder;
    ctx.lineWidth = 1.5;
    ctx.stroke();

    // Fixed speaker chip slot on top-left corner
    const label = (seg.speaker_label || seg.speaker || "").toUpperCase();
    ctx.font = `800 17px ${FONT_BODY}`;
    const chipW = Math.max(112, ctx.measureText(label).width + 32);
    roundRect(ctx, DOCK.badgeX, DOCK.badgeY, chipW, DOCK.badgeH, DOCK.badgeH / 2);
    ctx.fillStyle = seg.badge_bg || "#4A5A6A";
    ctx.fill();
    ctx.strokeStyle = "rgba(255,255,255,0.28)";
    ctx.lineWidth = 1.5;
    ctx.stroke();
    ctx.fillStyle = seg.badge_fg || "#F8F6F1";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(label, DOCK.badgeX + chipW / 2, DOCK.badgeY + DOCK.badgeH / 2 + 1);

    // Subtle text page crossfade (never moves vertically!)
    ctx.globalAlpha = dockAlpha * pageAlpha;
    const centerX = DOCK.x + DOCK.w / 2;
    if (activePage.lines.length === 1) {
      // Vertically centered single line inside fixed dock
      drawLineColorHighlighted(ctx, activePage.lines[0], centerX, (DOCK.line1Y + DOCK.line2Y) / 2, relMs, fontStr);
    } else {
      drawLineColorHighlighted(ctx, activePage.lines[0], centerX, DOCK.line1Y, relMs, fontStr);
      drawLineColorHighlighted(ctx, activePage.lines[1], centerX, DOCK.line2Y, relMs, fontStr);
    }

    ctx.restore();
  }

  global.STORY.drawSubtitles = drawSubtitles;
  global.STORY.SUBTITLE_DOCK = DOCK;
})(window);
