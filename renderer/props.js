// Story-critical crisp props (consistent callback drill, kresek, ARSIP RT paper, Essen bottles, stickers)
(function (global) {
  "use strict";
  const { PALETTE, FONT_BODY, FONT_DISPLAY, roundRect, drawShadow, drawPill, clamp } = global.STORY;

  function drawKresek(ctx, x, y, s, opts) {
    opts = opts || {};
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    if (opts.rot) ctx.rotate(opts.rot);

    // Soft shadow under bag if resting
    if (opts.shadow) drawShadow(ctx, 0, 34, 28, 7, 0.16);

    // Handles (tied or open)
    ctx.strokeStyle = PALETTE.outline;
    ctx.fillStyle = PALETTE.kresek;
    ctx.lineWidth = 2.4;
    if (opts.open) {
      // Open handles flopped aside
      ctx.beginPath();
      ctx.moveTo(-22, -16);
      ctx.quadraticCurveTo(-38, -32, -26, -42);
      ctx.quadraticCurveTo(-18, -30, -14, -18);
      ctx.fill();
      ctx.stroke();

      ctx.beginPath();
      ctx.moveTo(22, -16);
      ctx.quadraticCurveTo(38, -32, 26, -42);
      ctx.quadraticCurveTo(18, -30, 14, -18);
      ctx.fill();
      ctx.stroke();
    } else {
      ctx.beginPath();
      ctx.ellipse(-10, -24, 9, 13, -0.25, 0, Math.PI * 2);
      ctx.stroke();
      ctx.beginPath();
      ctx.ellipse(10, -24, 9, 13, 0.25, 0, Math.PI * 2);
      ctx.stroke();
    }

    // Bag body (identical charcoal-black plastic look)
    ctx.beginPath();
    ctx.moveTo(-20, -16);
    ctx.quadraticCurveTo(-31, 6, -27, 26);
    ctx.quadraticCurveTo(-24, 34, 0, 34);
    ctx.quadraticCurveTo(24, 34, 27, 26);
    ctx.quadraticCurveTo(31, 6, 20, -16);
    ctx.closePath();
    ctx.fillStyle = PALETTE.kresek;
    ctx.fill();
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2.4;
    ctx.stroke();

    // Subtle plastic sheen folds
    ctx.strokeStyle = PALETTE.kresekShine;
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.moveTo(-12, -8);
    ctx.quadraticCurveTo(-16, 10, -10, 24);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(8, -6);
    ctx.quadraticCurveTo(14, 10, 10, 20);
    ctx.stroke();

    // Small knot in middle if closed
    if (!opts.open) {
      ctx.fillStyle = "#292E32";
      ctx.beginPath();
      ctx.ellipse(0, -16, 9, 6, 0, 0, Math.PI * 2);
      ctx.fill();
    }

    ctx.restore();

    if (opts.tag) {
      drawPill(ctx, opts.tag, x, y - 58 * s, {
        bg: opts.tagBg || "rgba(47,52,55,0.88)",
        fg: "#FAF8F3",
        fontSize: 15,
        height: 28,
        px: 12,
      });
    }
  }

  function drawProposalPaper(ctx, x, y, s, opts) {
    opts = opts || {};
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    if (opts.rot) ctx.rotate(opts.rot);

    // Slight crumpled edges when wet
    roundRect(ctx, -42, -52, 84, 104, opts.wet ? 9 : 4);
    ctx.fillStyle = opts.wet ? "#EFECE2" : PALETTE.paper;
    ctx.fill();
    ctx.strokeStyle = opts.wet ? "#8F887A" : PALETTE.outlineSoft;
    ctx.lineWidth = 2.2;
    ctx.stroke();

    // Header bar
    ctx.fillStyle = "#4B6275";
    roundRect(ctx, -28, -36, 56, 8, 2);
    ctx.fill();

    // Title text
    ctx.fillStyle = PALETTE.outline;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = `900 8.5px ${FONT_BODY}`;
    ctx.fillText("PROPOSAL RW 08", 0, -22);

    // Body lines
    ctx.strokeStyle = "#A3A8AC";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(-26, -10); ctx.lineTo(26, -10);
    ctx.moveTo(-26, -1); ctx.lineTo(14, -1);
    ctx.stroke();

    // Highlighted "Anggaran Tenda" line
    roundRect(ctx, -34, 4, 68, 16, 3);
    ctx.fillStyle = "rgba(240, 200, 93, 0.48)";
    ctx.fill();
    ctx.fillStyle = "#3A3222";
    ctx.font = `900 8.2px ${FONT_BODY}`;
    ctx.fillText("Anggaran Tenda", 0, 12.5);

    // Red round official stamp: ARSIP RT
    ctx.save();
    ctx.translate(10, 31);
    ctx.rotate(-0.18);
    ctx.strokeStyle = PALETTE.stampRed;
    ctx.fillStyle = "rgba(188, 75, 69, 0.10)";
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.arc(0, 0, 17, 0, Math.PI * 2);
    ctx.fill();
    ctx.stroke();
    ctx.fillStyle = PALETTE.stampRed;
    ctx.font = `900 7.8px ${FONT_BODY}`;
    ctx.fillText("ARSIP", 0, -3.5);
    ctx.fillText("RT", 0, 4.5);
    ctx.restore();

    if (opts.wet) {
      // Water droplets
      ctx.fillStyle = "rgba(98, 151, 161, 0.55)";
      ctx.beginPath();
      ctx.arc(-22, 34, 3, 0, Math.PI * 2);
      ctx.arc(-29, 20, 2.2, 0, Math.PI * 2);
      ctx.fill();
    }

    ctx.restore();
  }

  function drawDrillFlashback(ctx, x, y, s, alpha) {
    if (alpha <= 0.01) return;
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.translate(x, y);
    ctx.scale(s, s);

    // Thought dots
    ctx.fillStyle = "#FAF8F3";
    ctx.strokeStyle = PALETTE.outlineSoft;
    ctx.lineWidth = 2;
    ctx.beginPath(); ctx.arc(-44, 48, 7, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.arc(-28, 34, 11, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

    // Main circle bubble
    ctx.beginPath();
    ctx.arc(0, 0, 52, 0, Math.PI * 2);
    ctx.fillStyle = "#FAF8F3";
    ctx.fill();
    ctx.strokeStyle = PALETTE.outlineSoft;
    ctx.lineWidth = 2.5;
    ctx.stroke();

    // Red cordless drill callback (matching previous Adit video!)
    ctx.save();
    ctx.translate(-4, 0);
    ctx.rotate(-0.18);
    // Drill bit
    ctx.fillStyle = "#B8C0C4";
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2;
    roundRect(ctx, 18, -12, 24, 6, 2);
    ctx.fill(); ctx.stroke();
    // Chuck
    ctx.fillStyle = PALETTE.drillDark;
    roundRect(ctx, 10, -15, 10, 12, 2);
    ctx.fill(); ctx.stroke();
    // Body
    ctx.fillStyle = PALETTE.drillRed;
    roundRect(ctx, -26, -18, 38, 18, 6);
    ctx.fill(); ctx.stroke();
    // Handle
    roundRect(ctx, -20, -2, 13, 28, 4);
    ctx.fill(); ctx.stroke();
    // Battery base
    ctx.fillStyle = PALETTE.stickerYellow;
    roundRect(ctx, -24, 22, 22, 9, 3);
    ctx.fill(); ctx.stroke();
    ctx.restore();

    // Soft forbidden ring + diagonal slash
    ctx.strokeStyle = "rgba(188, 75, 69, 0.85)";
    ctx.lineWidth = 6;
    ctx.beginPath();
    ctx.arc(0, 0, 38, 0, Math.PI * 2);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(-26, -26);
    ctx.lineTo(26, 26);
    ctx.stroke();

    ctx.restore();
  }

  function drawPhoneCallCard(ctx, x, y, s, alpha, t, callerName) {
    if (alpha <= 0.01) return;
    ctx.save();
    ctx.globalAlpha = alpha;
    const shake = Math.sin(t * 0.045) * 4;
    ctx.translate(x + shake, y);
    ctx.scale(s, s);

    // Subtle pulsing call rings
    const pulse = (t % 900) / 900;
    ctx.strokeStyle = `rgba(188, 75, 69, ${(1 - pulse) * 0.45})`;
    ctx.lineWidth = 3;
    roundRect(ctx, -96 - pulse * 14, -46 - pulse * 14, 192 + pulse * 28, 92 + pulse * 28, 24);
    ctx.stroke();

    // Card
    roundRect(ctx, -94, -42, 188, 84, 18);
    ctx.fillStyle = "#FAF8F3";
    ctx.fill();
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2.6;
    ctx.stroke();

    // Green phone icon pill
    ctx.fillStyle = "#4B9A5D";
    ctx.beginPath();
    ctx.arc(-62, 0, 20, 0, Math.PI * 2);
    ctx.fill();
    ctx.strokeStyle = "#FAF8F3";
    ctx.lineWidth = 3.2;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.arc(-62, 1, 9, Math.PI * 0.25, Math.PI * 1.15);
    ctx.stroke();

    ctx.textAlign = "left";
    ctx.textBaseline = "middle";
    ctx.fillStyle = "#6E767C";
    ctx.font = `700 12px ${FONT_BODY}`;
    ctx.fillText("PANGGILAN MASUK", -33, -12);
    ctx.fillStyle = PALETTE.outline;
    ctx.font = `900 20px ${FONT_DISPLAY}`;
    ctx.fillText(callerName || "BOKAP (RT)", -33, 12);

    ctx.restore();
  }

  function drawLaptop(ctx, x, y, s, closedRatio) {
    // closedRatio 0 = open, 1 = closed flat
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    // Base deck
    roundRect(ctx, -40, 2, 80, 10, 4);
    ctx.fillStyle = "#C7CCD0";
    ctx.fill();
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2;
    ctx.stroke();

    // Lid swinging shut
    const lidH = Math.max(4, (1 - clamp(closedRatio || 0, 0, 1)) * 46);
    roundRect(ctx, -37, 2 - lidH, 74, lidH, 4);
    ctx.fillStyle = "#8C98A4";
    ctx.fill();
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2;
    ctx.stroke();
    if (lidH > 16) {
      roundRect(ctx, -31, 6 - lidH, 62, lidH - 8, 2);
      ctx.fillStyle = "#E4EEF4";
      ctx.fill();
      // Subtle campus task bars
      ctx.fillStyle = "#95B0C4";
      ctx.fillRect(-24, 14 - lidH, 34, 4);
      ctx.fillRect(-24, 22 - lidH, 46, 3);
      ctx.fillRect(-24, 29 - lidH, 28, 3);
    }
    ctx.restore();
  }

  function drawSpoon(ctx, x, y, rot) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rot || 0);
    ctx.strokeStyle = PALETTE.outline;
    ctx.fillStyle = "#C8A47A";
    ctx.lineWidth = 2;
    roundRect(ctx, -4, -34, 8, 42, 4);
    ctx.fill(); ctx.stroke();
    ctx.beginPath();
    ctx.ellipse(0, -40, 11, 14, 0, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
    ctx.restore();
  }

  function drawFishingRod(ctx, x0, y0, tipX, tipY, bend, lineEndX, lineEndY, showFloat) {
    ctx.save();
    const ctrlX = (x0 + tipX) / 2 - bend * 0.25;
    const ctrlY = Math.min(y0, tipY) - 65 - bend * 0.65;
    // Rod blank
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 6;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.quadraticCurveTo(ctrlX, ctrlY, tipX, tipY);
    ctx.stroke();
    ctx.strokeStyle = "#5F4934";
    ctx.lineWidth = 3.5;
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.quadraticCurveTo(ctrlX, ctrlY, tipX, tipY);
    ctx.stroke();

    // Cork grip
    ctx.strokeStyle = "#B99269";
    ctx.lineWidth = 9;
    ctx.beginPath();
    ctx.moveTo(x0, y0);
    ctx.lineTo(x0 + (tipX - x0) * 0.14, y0 + (tipY - y0) * 0.14);
    ctx.stroke();

    // Fishing line
    if (lineEndX != null && lineEndY != null) {
      ctx.strokeStyle = "rgba(248, 246, 241, 0.85)";
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(tipX, tipY);
      ctx.lineTo(lineEndX, lineEndY);
      ctx.stroke();

      if (showFloat) {
        // Bobber float
        ctx.fillStyle = PALETTE.stampRed;
        ctx.strokeStyle = PALETTE.outline;
        ctx.lineWidth = 1.8;
        ctx.beginPath();
        ctx.arc(lineEndX, lineEndY, 7, Math.PI, Math.PI * 2);
        ctx.fill();
        ctx.fillStyle = "#FAF8F3";
        ctx.beginPath();
        ctx.arc(lineEndX, lineEndY, 7, 0, Math.PI);
        ctx.fill();
        ctx.beginPath();
        ctx.arc(lineEndX, lineEndY, 7, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
    ctx.restore();
  }

  function drawSerokan(ctx, hx, hy, nx, ny, radius) {
    ctx.save();
    // Long bamboo handle
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 9;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(hx, hy);
    ctx.lineTo(nx, ny);
    ctx.stroke();
    ctx.strokeStyle = "#B38E63";
    ctx.lineWidth = 5;
    ctx.beginPath();
    ctx.moveTo(hx, hy);
    ctx.lineTo(nx, ny);
    ctx.stroke();

    // Net hoop + subtle mesh
    const r = radius || 58;
    ctx.beginPath();
    ctx.ellipse(nx, ny + r * 0.12, r, r * 0.56, 0, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(74, 128, 96, 0.28)";
    ctx.fill();
    ctx.strokeStyle = "#48745B";
    ctx.lineWidth = 1.4;
    for (let dx = -r * 0.7; dx <= r * 0.7; dx += 18) {
      ctx.beginPath();
      ctx.moveTo(nx + dx, ny - r * 0.35);
      ctx.lineTo(nx + dx * 0.75, ny + r * 0.55);
      ctx.stroke();
    }
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 4.5;
    ctx.beginPath();
    ctx.ellipse(nx, ny + r * 0.12, r, r * 0.56, 0, 0, Math.PI * 2);
    ctx.stroke();
    ctx.restore();
  }

  function drawEssenBottle(ctx, x, y, s, label) {
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    // Cap
    roundRect(ctx, -9, -46, 18, 12, 3);
    ctx.fillStyle = "#3E4A52";
    ctx.fill();
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2;
    ctx.stroke();
    // Neck
    roundRect(ctx, -7, -36, 14, 10, 2);
    ctx.fillStyle = PALETTE.bottleAmber;
    ctx.fill();
    ctx.stroke();
    // Body
    roundRect(ctx, -18, -26, 36, 54, 8);
    ctx.fillStyle = PALETTE.bottleAmber;
    ctx.fill();
    ctx.stroke();
    // Shine
    ctx.fillStyle = "rgba(255,248,225,0.45)";
    roundRect(ctx, -13, -20, 6, 40, 3);
    ctx.fill();
    // Cream label
    roundRect(ctx, -16, -12, 32, 26, 3);
    ctx.fillStyle = "#F7F3E9";
    ctx.fill();
    ctx.strokeStyle = "#8C7D6B";
    ctx.lineWidth = 1.2;
    ctx.stroke();
    ctx.fillStyle = PALETTE.outline;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = `900 6.5px ${FONT_BODY}`;
    ctx.fillText(label || "ESSEN", 0, -4);
    ctx.fillStyle = PALETTE.stampRed;
    ctx.font = `800 5.8px ${FONT_BODY}`;
    ctx.fillText("RW 08", 0, 5);
    ctx.restore();
  }

  function drawRedFolder(ctx, x, y, s, opts) {
    opts = opts || {};
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    if (opts.rot) ctx.rotate(opts.rot);

    // Back tab
    roundRect(ctx, -40, -56, 36, 14, 4);
    ctx.fillStyle = "#A04941";
    ctx.fill();
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2.4;
    ctx.stroke();

    // Folder cover
    roundRect(ctx, -44, -48, 88, 108, 6);
    ctx.fillStyle = PALETTE.folderRed;
    ctx.fill();
    ctx.stroke();

    // Small white title strip
    roundRect(ctx, -30, -34, 60, 22, 3);
    ctx.fillStyle = "#FAF6EE";
    ctx.fill();
    ctx.fillStyle = PALETTE.outline;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = `900 8.5px ${FONT_BODY}`;
    ctx.fillText("PROPOSAL", 0, -23);

    // Warning stickers (1 or 2 layers!)
    const layers = opts.doubleSticker ? 2 : (opts.sticker ? 1 : 0);
    for (let i = 0; i < layers; i++) {
      ctx.save();
      ctx.translate(i === 1 ? 4 : -2, 16 + i * 24);
      ctx.rotate(i === 1 ? 0.08 : -0.07);
      roundRect(ctx, -36, -12, 72, 24, 5);
      ctx.fillStyle = PALETTE.stickerYellow;
      ctx.fill();
      ctx.strokeStyle = PALETTE.stickerInk;
      ctx.lineWidth = 1.8;
      ctx.stroke();
      ctx.fillStyle = PALETTE.stickerInk;
      ctx.font = `900 8.2px ${FONT_BODY}`;
      ctx.fillText("HATI-HATI: AMIS", 0, 1);
      ctx.restore();
    }

    ctx.restore();
  }

  function drawAromaCloud(ctx, x, y, t, strength) {
    if (strength <= 0.01) return;
    ctx.save();
    ctx.globalAlpha = clamp(strength, 0, 1);
    const drift = Math.sin(t * 0.0028) * 10;
    // Soft sage-olive puffs (tasteful, NOT neon green!)
    const puffs = [
      { ox: -16 + drift * 0.5, oy: -18, r: 28 },
      { ox: 14 - drift * 0.4, oy: -28, r: 34 },
      { ox: -38 + drift * 0.8, oy: -58, r: 30 },
      { ox: 42 + drift * 0.6, oy: -66, r: 32 },
      { ox: 2 + drift, oy: -82, r: 38 },
      { ox: -28 - drift * 0.4, oy: -110, r: 26 },
      { ox: 26 + drift * 0.4, oy: -118, r: 28 },
    ];
    for (const p of puffs) {
      ctx.beginPath();
      ctx.arc(x + p.ox, y + p.oy, p.r, 0, Math.PI * 2);
      ctx.fillStyle = PALETTE.mistSage;
      ctx.fill();
    }
    // Wavy aroma lines
    ctx.strokeStyle = PALETTE.mistStroke;
    ctx.lineWidth = 2.6;
    ctx.lineCap = "round";
    for (let i = -1; i <= 1; i++) {
      const bx = x + i * 32;
      ctx.beginPath();
      for (let sy = 0; sy < 90; sy += 6) {
        const wx = bx + Math.sin(sy * 0.08 + t * 0.005 + i * 2) * 8;
        const wy = y - 10 - sy;
        if (sy === 0) ctx.moveTo(wx, wy);
        else ctx.lineTo(wx, wy);
      }
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawGoldenSparkles(ctx, x, y, t, strength) {
    if (strength <= 0.01) return;
    ctx.save();
    ctx.globalAlpha = clamp(strength, 0, 1);
    const pts = [
      [-85, -35, 11], [82, -48, 13], [-42, -98, 9], [46, -108, 12],
      [0, -135, 10], [-115, -90, 8], [110, -82, 9],
    ];
    for (let i = 0; i < pts.length; i++) {
      const [ox, oy, baseR] = pts[i];
      const pulse = 0.65 + 0.35 * Math.sin(t * 0.006 + i * 1.4);
      const r = baseR * pulse;
      ctx.save();
      ctx.translate(x + ox, y + oy + Math.sin(t * 0.003 + i) * 5);
      ctx.fillStyle = PALETTE.gold;
      ctx.beginPath();
      for (let k = 0; k < 8; k++) {
        const rad = k % 2 === 0 ? r : r * 0.36;
        const ang = (k * Math.PI) / 4;
        if (k === 0) ctx.moveTo(Math.cos(ang) * rad, Math.sin(ang) * rad);
        else ctx.lineTo(Math.cos(ang) * rad, Math.sin(ang) * rad);
      }
      ctx.closePath();
      ctx.fill();
      ctx.restore();
    }
    ctx.restore();
  }

  function drawComicPop(ctx, text, cx, cy, scale, opts) {
    if (scale <= 0.02) return;
    opts = opts || {};
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(scale, scale);
    ctx.rotate(opts.rot || -0.08);
    ctx.font = `900 ${opts.fontSize || 48}px ${FONT_DISPLAY}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.lineJoin = "round";
    ctx.lineWidth = 10;
    ctx.strokeStyle = PALETTE.outline;
    ctx.strokeText(text, 0, 0);
    ctx.fillStyle = opts.fill || PALETTE.stickerYellow;
    ctx.fillText(text, 0, 0);
    ctx.restore();
  }

  global.STORY.props = {
    drawKresek,
    drawProposalPaper,
    drawDrillFlashback,
    drawPhoneCallCard,
    drawLaptop,
    drawSpoon,
    drawFishingRod,
    drawSerokan,
    drawEssenBottle,
    drawRedFolder,
    drawAromaCloud,
    drawGoldenSparkles,
    drawComicPop,
  };
})(window);
