// Bright, calm, warm daylight Indonesian storybook backgrounds (720x1280 logical)
(function (global) {
  "use strict";
  const { PALETTE, FONT_BODY, FONT_DISPLAY, roundRect, drawCloud } = global.STORY;

  function drawTreeLine(ctx, baseY, color, seedShift, scale) {
    ctx.save();
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(-40, baseY + 60);
    for (let x = -40; x <= 780; x += 48) {
      const h = (26 + Math.sin((x + seedShift) * 0.025) * 14 + Math.cos((x + seedShift) * 0.06) * 8) * scale;
      ctx.quadraticCurveTo(x + 12, baseY - h - 18 * scale, x + 24, baseY - h);
      ctx.quadraticCurveTo(x + 36, baseY - h - 14 * scale, x + 48, baseY - h * 0.45);
    }
    ctx.lineTo(780, baseY + 60);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  function drawGazebo(ctx, x, y, roofColor, s) {
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    // Bamboo posts
    ctx.fillStyle = PALETTE.bamboo;
    ctx.strokeStyle = PALETTE.outlineSoft;
    ctx.lineWidth = 1.6;
    ctx.fillRect(-38, -28, 6, 46); ctx.strokeRect(-38, -28, 6, 46);
    ctx.fillRect(32, -28, 6, 46); ctx.strokeRect(32, -28, 6, 46);
    // Back low rail
    ctx.fillStyle = "#C6AF8A";
    ctx.fillRect(-36, 4, 72, 5);
    // Triangular muted roof
    ctx.beginPath();
    ctx.moveTo(-52, -24);
    ctx.lineTo(0, -64);
    ctx.lineTo(52, -24);
    ctx.closePath();
    ctx.fillStyle = roofColor;
    ctx.fill();
    ctx.strokeStyle = PALETTE.outlineSoft;
    ctx.lineWidth = 2;
    ctx.stroke();
    // Soft highlight strip
    ctx.beginPath();
    ctx.moveTo(-40, -26);
    ctx.lineTo(0, -58);
    ctx.lineTo(-4, -26);
    ctx.closePath();
    ctx.fillStyle = "rgba(255,255,255,0.12)";
    ctx.fill();
    ctx.restore();
  }

  function drawLilyPad(ctx, x, y, r, rot) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rot);
    ctx.fillStyle = "#7BA181";
    ctx.strokeStyle = "#527358";
    ctx.lineWidth = 1.4;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.arc(0, 0, r, 0.25, Math.PI * 2 - 0.25);
    ctx.closePath();
    ctx.fill();
    ctx.stroke();
    ctx.restore();
  }

  function drawGalatamaBG(ctx, t, opts) {
    opts = opts || {};
    // 1. Soft morning sky
    const sky = ctx.createLinearGradient(0, 0, 0, 460);
    sky.addColorStop(0, PALETTE.skyTop);
    sky.addColorStop(0.55, PALETTE.skyMid);
    sky.addColorStop(1, PALETTE.skyHorizon);
    ctx.fillStyle = sky;
    ctx.fillRect(-200, -60, 1120, 520);

    // Gentle morning sun glow (top right, calm pastel!)
    const sunGrad = ctx.createRadialGradient(590, 128, 12, 590, 128, 175);
    sunGrad.addColorStop(0, "rgba(255, 249, 224, 0.85)");
    sunGrad.addColorStop(0.35, "rgba(255, 243, 206, 0.28)");
    sunGrad.addColorStop(1, "rgba(255, 243, 206, 0)");
    ctx.fillStyle = sunGrad;
    ctx.beginPath();
    ctx.arc(590, 128, 175, 0, Math.PI * 2);
    ctx.fill();

    // Drifting clouds
    const drift = (t * 0.006) % 900;
    drawCloud(ctx, ((90 + drift) % 920) - 100, 120, 0.92);
    drawCloud(ctx, ((420 + drift * 0.65) % 940) - 110, 176, 0.72);
    drawCloud(ctx, ((660 + drift * 0.45) % 960) - 120, 96, 0.62);

    // 2. Distant sage tree silhouettes
    drawTreeLine(ctx, 355, PALETTE.treeBack, 18, 1.05);
    drawTreeLine(ctx, 376, PALETTE.treeFront, 95, 0.78);

    // 3. Far grass embankment
    const bankGrad = ctx.createLinearGradient(0, 360, 0, 445);
    bankGrad.addColorStop(0, PALETTE.grassLight);
    bankGrad.addColorStop(1, PALETTE.grassBank);
    ctx.fillStyle = bankGrad;
    ctx.fillRect(-200, 365, 1120, 86);

    // 4. Four muted pastel gazebos (far bank lapak)
    drawGazebo(ctx, 88, 392, PALETTE.roofColors[0], 0.95);
    drawGazebo(ctx, 255, 392, PALETTE.roofColors[1], 0.95);
    drawGazebo(ctx, 468, 392, PALETTE.roofColors[2], 0.95);
    drawGazebo(ctx, 636, 392, PALETTE.roofColors[3], 0.95);

    // Clean GALATAMA wooden sign centered neatly (safe background zone!)
    ctx.save();
    ctx.fillStyle = "#7D6247";
    ctx.fillRect(356, 350, 8, 56);
    roundRect(ctx, 290, 306, 140, 46, 10);
    ctx.fillStyle = "#FAF6EE";
    ctx.fill();
    ctx.strokeStyle = "#48745B";
    ctx.lineWidth = 4;
    ctx.stroke();
    ctx.fillStyle = "#3B624B";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = `900 21px ${FONT_DISPLAY}`;
    ctx.fillText("GALATAMA", 360, 330);
    ctx.restore();

    // 5. Pond water (calm natural teal-jade!)
    const pondGrad = ctx.createLinearGradient(0, 445, 0, 820);
    pondGrad.addColorStop(0, PALETTE.pondTop);
    pondGrad.addColorStop(1, PALETTE.pondBottom);
    ctx.fillStyle = pondGrad;
    ctx.fillRect(-200, 445, 1120, 385);

    // Subtle pond bank stone edge
    ctx.fillStyle = "#9BA39A";
    ctx.fillRect(-200, 442, 1120, 8);

    // Animated soft sunlit horizontal water shimmer streaks
    ctx.save();
    for (let i = 0; i < 14; i++) {
      const y = 468 + i * 24;
      const sx = ((i * 117 + t * (0.015 + (i % 3) * 0.005)) % 820) - 80;
      const w = 48 + (i % 4) * 20;
      ctx.fillStyle = "rgba(232, 246, 244, 0.16)";
      roundRect(ctx, sx, y, w, 4.5, 2.5);
      ctx.fill();
    }
    ctx.restore();

    // Calm lily pads on outer corners
    drawLilyPad(ctx, 76, 515, 20, 0.3);
    drawLilyPad(ctx, 118, 535, 14, 1.4);
    drawLilyPad(ctx, 648, 520, 19, 2.2);
    drawLilyPad(ctx, 614, 542, 13, 0.8);

    // Subtle silhouette fish swimming gently beneath water
    for (let f = 0; f < 2; f++) {
      const fx = ((f * 360 + t * 0.025) % 860) - 70;
      const fy = 560 + f * 75 + Math.sin(t * 0.002 + f * 2) * 8;
      ctx.save();
      ctx.translate(fx, fy);
      ctx.fillStyle = "rgba(220, 232, 224, 0.14)";
      ctx.beginPath();
      ctx.ellipse(0, 0, 22, 8, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.beginPath();
      ctx.moveTo(-18, 0);
      ctx.lineTo(-30, -8);
      ctx.lineTo(-30, 8);
      ctx.closePath();
      ctx.fill();
      ctx.restore();
    }

    // 6. Optional expanding ripples on pond (cast/plop/strike)
    if (opts.ripple) {
      const { x, y, progress } = opts.ripple;
      for (let k = 0; k < 3; k++) {
        const p = progress - k * 0.22;
        if (p > 0 && p < 1) {
          ctx.save();
          ctx.strokeStyle = `rgba(244, 250, 248, ${(1 - p) * 0.72})`;
          ctx.lineWidth = 3 - p * 1.5;
          ctx.beginPath();
          ctx.ellipse(x, y, 16 + p * 92, 6 + p * 28, 0, 0, Math.PI * 2);
          ctx.stroke();
          ctx.restore();
        }
      }
    }

    // 7. Foreground wooden lapak deck walkway (where Adit & Padil sit/stand!)
    ctx.fillStyle = PALETTE.deckEdge;
    ctx.fillRect(-200, 742, 1120, 28);
    // Support posts dipping gently into water
    for (let px = 40; px <= 680; px += 160) {
      ctx.fillStyle = "#6F6456";
      ctx.fillRect(px, 756, 22, 26);
    }
    ctx.fillStyle = PALETTE.deckBase;
    ctx.fillRect(-200, 764, 1120, 580);
    // Horizontal plank seams
    ctx.strokeStyle = PALETTE.deckPlank;
    ctx.lineWidth = 2;
    for (let py = 796; py < 1100; py += 46) {
      ctx.beginPath();
      ctx.moveTo(-60, py);
      ctx.lineTo(780, py);
      ctx.stroke();
    }
    // Subtle top highlight trim along deck front
    ctx.fillStyle = "rgba(255,252,244,0.35)";
    ctx.fillRect(-200, 764, 1120, 5);
  }

  function drawBalaiRWBG(ctx, t, opts) {
    opts = opts || {};
    // 1. Bright warm cream wall
    ctx.fillStyle = PALETTE.wallCream;
    ctx.fillRect(-200, -60, 1120, 860);

    // Lower sage wainscot paneling
    ctx.fillStyle = PALETTE.wallWainscot;
    ctx.fillRect(-200, 530, 1120, 290);
    ctx.fillStyle = PALETTE.wallTrim;
    ctx.fillRect(-200, 524, 1120, 12);

    // Ceiling soft shadow trim
    ctx.fillStyle = "#E8E1D3";
    ctx.fillRect(-200, -60, 1120, 140);
    ctx.fillStyle = PALETTE.wallTrim;
    ctx.fillRect(-200, 78, 1120, 10);

    // 2. Two tall sunlit louvered windows showing soft blue sky & garden leaves
    const winXs = [68, 502];
    for (const wx of winXs) {
      roundRect(ctx, wx, 182, 150, 240, 8);
      ctx.fillStyle = PALETTE.windowSky;
      ctx.fill();
      // Garden greenery outside bottom half
      ctx.fillStyle = PALETTE.treeBack;
      ctx.beginPath();
      ctx.arc(wx + 42, 396, 46, Math.PI, Math.PI * 2);
      ctx.arc(wx + 108, 404, 52, Math.PI, Math.PI * 2);
      ctx.lineTo(wx + 150, 422);
      ctx.lineTo(wx, 422);
      ctx.closePath();
      ctx.fill();
      // Soft window mullion panes
      ctx.strokeStyle = "#F9F6EE";
      ctx.lineWidth = 6;
      ctx.beginPath();
      ctx.moveTo(wx + 75, 182); ctx.lineTo(wx + 75, 422);
      ctx.moveTo(wx, 302); ctx.lineTo(wx + 150, 302);
      ctx.stroke();
      // Wooden frame
      roundRect(ctx, wx, 182, 150, 240, 8);
      ctx.strokeStyle = PALETTE.wallTrim;
      ctx.lineWidth = 7;
      ctx.stroke();
    }

    // Soft daylight diagonal shafts across room (airy, bright, calm!)
    ctx.save();
    ctx.fillStyle = "rgba(255, 250, 232, 0.24)";
    ctx.beginPath();
    ctx.moveTo(68, 182); ctx.lineTo(218, 182); ctx.lineTo(350, 760); ctx.lineTo(140, 760);
    ctx.closePath();
    ctx.fill();
    ctx.beginPath();
    ctx.moveTo(502, 182); ctx.lineTo(652, 182); ctx.lineTo(760, 760); ctx.lineTo(540, 760);
    ctx.closePath();
    ctx.fill();
    ctx.restore();

    // 3. Center Bulletin Board ("PAPAN INFO RW 08")
    ctx.save();
    roundRect(ctx, 258, 224, 204, 156, 8);
    ctx.fillStyle = PALETTE.wallTrim;
    ctx.fill();
    roundRect(ctx, 268, 234, 184, 136, 4);
    ctx.fillStyle = PALETTE.boardCork;
    ctx.fill();
    // Pinned clean pastel notes
    ctx.fillStyle = "#FAF7EF";
    ctx.fillRect(284, 254, 58, 44);
    ctx.fillRect(354, 250, 80, 56);
    ctx.fillStyle = "#E7EFCB";
    ctx.fillRect(288, 308, 72, 46);
    ctx.fillStyle = "#F7E2B8";
    ctx.fillRect(372, 314, 62, 38);
    // Tiny pin dots
    ctx.fillStyle = PALETTE.stampRed;
    ctx.beginPath(); ctx.arc(313, 258, 3.5, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(394, 254, 3.5, 0, Math.PI * 2); ctx.fill();
    // Title banner
    roundRect(ctx, 276, 186, 168, 30, 8);
    ctx.fillStyle = "#48655A";
    ctx.fill();
    ctx.fillStyle = "#F8F6F1";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = `800 13px ${FONT_BODY}`;
    ctx.fillText("BALAI WARGA RW 08", 360, 202);
    ctx.restore();

    // Wall clock above board
    ctx.save();
    ctx.translate(360, 140);
    ctx.fillStyle = "#FAF8F3";
    ctx.strokeStyle = PALETTE.wallTrim;
    ctx.lineWidth = 4;
    ctx.beginPath(); ctx.arc(0, 0, 26, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2.6;
    ctx.lineCap = "round";
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(0, -14); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(12, 4); ctx.stroke();
    ctx.restore();

    // 4. Indoor potted palm plant on far left corner
    ctx.save();
    ctx.translate(48, 590);
    // Leaves
    const leafAngles = [-1.2, -0.7, -0.2, 0.35, 0.8];
    ctx.fillStyle = "#6F9475";
    for (const a of leafAngles) {
      ctx.save();
      ctx.rotate(a + Math.sin(t * 0.0014 + a) * 0.03);
      ctx.beginPath();
      ctx.ellipse(0, -52, 11, 36, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.restore();
    }
    // Terracotta pot
    ctx.fillStyle = PALETTE.potClay;
    ctx.strokeStyle = PALETTE.outlineSoft;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(-22, 0); ctx.lineTo(22, 0); ctx.lineTo(16, 42); ctx.lineTo(-16, 42); ctx.closePath();
    ctx.fill(); ctx.stroke();
    ctx.restore();

    // 5. Warm ivory-greige ceramic tiled floor
    ctx.fillStyle = PALETTE.floorTileA;
    ctx.fillRect(-200, 740, 1120, 600);
    ctx.strokeStyle = "#CFC7B8";
    ctx.lineWidth = 1.6;
    for (let fy = 780; fy < 1260; fy += 64) {
      ctx.beginPath(); ctx.moveTo(-60, fy); ctx.lineTo(780, fy); ctx.stroke();
    }
    for (let fx = 0; fx <= 760; fx += 90) {
      ctx.beginPath(); ctx.moveTo(fx, 740); ctx.lineTo(fx + (fx - 360) * 0.25, 1300); ctx.stroke();
    }
  }

  function drawBalaiTable(ctx, bounceY) {
    const ty = 748 + (bounceY || 0);
    ctx.save();
    // Table legs
    ctx.fillStyle = "#8C694A";
    ctx.fillRect(108, ty + 52, 22, 180);
    ctx.fillRect(590, ty + 52, 22, 180);

    // Table surface
    roundRect(ctx, 74, ty - 8, 572, 66, 12);
    ctx.fillStyle = PALETTE.tableTop;
    ctx.fill();
    ctx.strokeStyle = PALETTE.outlineSoft;
    ctx.lineWidth = 2.6;
    ctx.stroke();

    // Cream cloth overhang + sage runner
    roundRect(ctx, 94, ty + 16, 532, 46, 8);
    ctx.fillStyle = PALETTE.tableCloth;
    ctx.fill();
    ctx.strokeStyle = "#C9C1B2";
    ctx.lineWidth = 2;
    ctx.stroke();
    roundRect(ctx, 278, ty + 16, 164, 48, 4);
    ctx.fillStyle = PALETTE.tableClothEdge;
    ctx.fill();

    // Two calm warm glasses of tea + small kue plate
    const glasses = [174, 540];
    for (const gx of glasses) {
      roundRect(ctx, gx - 14, ty - 28, 28, 34, 4);
      ctx.fillStyle = "rgba(255,255,255,0.75)";
      ctx.fill();
      ctx.strokeStyle = "#7D8588";
      ctx.lineWidth = 1.6;
      ctx.stroke();
      ctx.fillStyle = "#B77C42";
      ctx.fillRect(gx - 11, ty - 14, 22, 17);
    }
    // Plate of traditional snacks
    ctx.fillStyle = "#FAF8F3";
    ctx.strokeStyle = "#C4BDB0";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.ellipse(244, ty + 2, 30, 9, 0, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#95B083";
    ctx.beginPath(); ctx.arc(234, ty - 4, 8, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#E4BC74";
    ctx.beginPath(); ctx.arc(250, ty - 5, 9, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  }

  function drawTerasRTBG(ctx, t, opts) {
    opts = opts || {};
    const doorOpen = opts.doorOpen != null ? opts.doorOpen : 0.72;

    // 1. Golden morning sky peeking along top/sides
    const sky = ctx.createLinearGradient(0, 0, 0, 320);
    sky.addColorStop(0, PALETTE.porchSkyTop);
    sky.addColorStop(1, PALETTE.porchSkyBot);
    ctx.fillStyle = sky;
    ctx.fillRect(-200, -60, 1120, 380);
    drawCloud(ctx, 560 + Math.sin(t * 0.0008) * 14, 110, 0.65);

    // 2. Warm cream house façade
    ctx.fillStyle = PALETTE.facadeCream;
    ctx.fillRect(-200, 320, 1120, 420); // dinding penuh sampai tepi layar
    ctx.fillRect(46, 170, 628, 630);
    // Warm tiled eaves overhang
    ctx.fillStyle = "#A97556";
    ctx.beginPath();
    ctx.moveTo(-10, 180);
    ctx.lineTo(360, 102);
    ctx.lineTo(730, 180);
    ctx.closePath();
    ctx.fill();
    ctx.strokeStyle = PALETTE.outlineSoft;
    ctx.lineWidth = 2.6;
    ctx.stroke();
    // Subtle plaster molding
    ctx.fillStyle = PALETTE.facadeTrim;
    ctx.fillRect(46, 618, 628, 8);

    // Small house number plaque ("RT 08")
    roundRect(ctx, 314, 240, 92, 34, 6);
    ctx.fillStyle = "#3E5B4C";
    ctx.fill();
    ctx.fillStyle = "#F8F6F1";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.font = `800 15px ${FONT_BODY}`;
    ctx.fillText("RT 08", 360, 258);

    // 3. Sage wooden front doorway (with warm bright interior behind!)
    roundRect(ctx, 132, 318, 178, 412, 8);
    ctx.fillStyle = "#F2E2C4"; // warm sunlit interior behind door
    ctx.fill();
    // Door frame
    ctx.strokeStyle = "#8C6D4E";
    ctx.lineWidth = 10;
    ctx.stroke();

    // Door leaf swinging open smoothly
    const leafW = Math.max(24, 172 * (1 - doorOpen * 0.72));
    ctx.save();
    ctx.fillStyle = PALETTE.doorSage;
    ctx.strokeStyle = PALETTE.doorDark;
    ctx.lineWidth = 3;
    ctx.fillRect(136, 323, leafW, 402);
    ctx.strokeRect(136, 323, leafW, 402);
    // Decorative inset panels
    if (leafW > 55) {
      ctx.strokeStyle = "rgba(255,255,255,0.22)";
      ctx.lineWidth = 2.5;
      ctx.strokeRect(150, 356, leafW - 28, 130);
      ctx.strokeRect(150, 520, leafW - 28, 160);
      // Brass doorknob
      ctx.fillStyle = "#D4AF5F";
      ctx.beginPath();
      ctx.arc(136 + leafW - 18, 525, 6.5, 0, Math.PI * 2);
      ctx.fill();
    }
    ctx.restore();

    // 4. Right sunlit house window
    roundRect(ctx, 416, 344, 186, 172, 8);
    ctx.fillStyle = "#DCECF2";
    ctx.fill();
    ctx.strokeStyle = "#8C6D4E";
    ctx.lineWidth = 8;
    ctx.stroke();
    ctx.strokeStyle = "#F8F4EC";
    ctx.lineWidth = 4;
    ctx.beginPath();
    ctx.moveTo(509, 344); ctx.lineTo(509, 516);
    ctx.moveTo(416, 430); ctx.lineTo(602, 430);
    ctx.stroke();

    // 5. Porch tiled floor & warm morning sunlight strip
    ctx.fillStyle = PALETTE.porchFloor;
    ctx.fillRect(-200, 728, 1120, 620);
    ctx.strokeStyle = "#C4B8A5";
    ctx.lineWidth = 2;
    for (let y = 768; y < 1200; y += 54) {
      ctx.beginPath(); ctx.moveTo(-200, y); ctx.lineTo(920, y); ctx.stroke();
    }
    for (let x = 20; x <= 740; x += 88) {
      ctx.beginPath(); ctx.moveTo(x, 728); ctx.lineTo(x + (x - 360) * 0.16, 1300); ctx.stroke();
    }

    // Terracotta pots with muted bougainvillea blossoms
    const pots = [86, 636];
    for (const px of pots) {
      ctx.save();
      ctx.translate(px, 702);
      // Foliage
      ctx.fillStyle = "#6F946E";
      ctx.beginPath();
      ctx.arc(-12, -32, 22, 0, Math.PI * 2);
      ctx.arc(14, -36, 24, 0, Math.PI * 2);
      ctx.arc(0, -52, 20, 0, Math.PI * 2);
      ctx.fill();
      // Muted rose blossoms
      ctx.fillStyle = PALETTE.bougenville;
      for (const [bx, by] of [[-14, -46], [10, -52], [20, -28], [-2, -26]]) {
        ctx.beginPath(); ctx.arc(bx, by, 7, 0, Math.PI * 2); ctx.fill();
      }
      // Clay pot
      ctx.fillStyle = PALETTE.potClay;
      ctx.strokeStyle = PALETTE.outlineSoft;
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(-22, -6); ctx.lineTo(22, -6); ctx.lineTo(15, 36); ctx.lineTo(-15, 36); ctx.closePath();
      ctx.fill(); ctx.stroke();
      ctx.restore();
    }

    // Tidy porch wooden side table (right side) ready for Essen bottles!
    roundRect(ctx, 456, 742, 204, 18, 5);
    ctx.fillStyle = "#B88F67";
    ctx.fill();
    ctx.strokeStyle = PALETTE.outlineSoft;
    ctx.lineWidth = 2.2;
    ctx.stroke();
    ctx.fillStyle = "#8C6949";
    ctx.fillRect(470, 760, 14, 108);
    ctx.fillRect(632, 760, 14, 108);
  }

  global.STORY.backgrounds = {
    drawGalatamaBG,
    drawBalaiRWBG,
    drawBalaiTable,
    drawTerasRTBG,
  };
})(window);
