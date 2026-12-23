// Expressive, consistent, soft-shaded storybook characters (matching Adit's green shirt canon!)
(function (global) {
  "use strict";
  const { PALETTE, FONT_BODY, roundRect, drawShadow, clamp } = global.STORY;

  function shouldBlink(t, seed) {
    const cycle = (t + seed * 731) % 3400;
    return cycle > 3220;
  }

  function drawEyes(ctx, ey, spread, expr, blink) {
    const xs = [-spread, spread];
    ctx.save();
    for (let i = 0; i < 2; i++) {
      const ex = xs[i];
      if (blink || expr === "ecstatic" || expr === "eureka") {
        ctx.strokeStyle = PALETTE.outline;
        ctx.lineWidth = 3;
        ctx.lineCap = "round";
        ctx.beginPath();
        if (expr === "ecstatic" || expr === "eureka") {
          ctx.arc(ex, ey + 2, 6.5, Math.PI * 1.1, Math.PI * 1.9);
        } else {
          ctx.moveTo(ex - 6, ey);
          ctx.lineTo(ex + 6, ey);
        }
        ctx.stroke();
      } else {
        const r = expr === "shock" || expr === "panic" ? 5.6 : 4.5;
        ctx.fillStyle = PALETTE.outline;
        ctx.beginPath();
        ctx.ellipse(ex, ey, r * 0.9, r, 0, 0, Math.PI * 2);
        ctx.fill();
        // Tiny warm highlight
        ctx.fillStyle = "#FFFFFF";
        ctx.beginPath();
        ctx.arc(ex - 1.5, ey - 1.8, 1.5, 0, Math.PI * 2);
        ctx.fill();
      }
    }

    // Eyebrows driven cleanly by emotion
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 3;
    ctx.lineCap = "round";
    const by = ey - 11;
    for (let i = 0; i < 2; i++) {
      const side = i === 0 ? -1 : 1;
      const ex = xs[i];
      ctx.beginPath();
      if (expr === "angry" || expr === "suspicious") {
        ctx.moveTo(ex - side * 7, by + 3);
        ctx.lineTo(ex + side * 7, by - 2);
      } else if (expr === "panic" || expr === "nervous" || expr === "shock") {
        ctx.moveTo(ex - side * 7, by - 4);
        ctx.lineTo(ex + side * 7, by + 1);
      } else if (expr === "confused") {
        if (i === 0) {
          ctx.moveTo(ex - 7, by - 3); ctx.lineTo(ex + 7, by - 1);
        } else {
          ctx.moveTo(ex - 7, by + 2); ctx.lineTo(ex + 7, by - 2);
        }
      } else if (expr === "smug" || expr === "confident" || expr === "playful") {
        ctx.moveTo(ex - 6, by + (i === 0 ? 1 : -3));
        ctx.lineTo(ex + 6, by - (i === 0 ? 2 : 0));
      } else if (expr === "deadpan") {
        ctx.moveTo(ex - 7, by + 1);
        ctx.lineTo(ex + 7, by + 1);
      } else if (expr === "disgust") {
        ctx.moveTo(ex - side * 7, by + 2);
        ctx.lineTo(ex + side * 7, by - 1);
      } else if (expr === "intrigued") {
        ctx.moveTo(ex - 6, by - 1);
        ctx.lineTo(ex + 6, by - 3);
      } else {
        ctx.moveTo(ex - 6, by - 1);
        ctx.lineTo(ex + 6, by - 1);
      }
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawMouth(ctx, my, expr, talk) {
    const open = clamp(talk || 0, 0, 1);
    ctx.save();
    ctx.strokeStyle = PALETTE.outline;
    ctx.fillStyle = "#5F3230";
    ctx.lineWidth = 2.8;
    ctx.lineCap = "round";

    if (open > 0.14) {
      const rx = 6 + open * 4;
      const ry = 3 + open * 8.5;
      ctx.beginPath();
      ctx.ellipse(0, my + 1, rx, ry, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      // Hint of tongue
      if (ry > 6) {
        ctx.fillStyle = "#C96D68";
        ctx.beginPath();
        ctx.ellipse(0, my + ry * 0.45, rx * 0.52, ry * 0.35, 0, 0, Math.PI);
        ctx.fill();
      }
    } else if (expr === "smile" || expr === "smug" || expr === "proud" || expr === "playful" || expr === "confident" || expr === "eureka" || expr === "ecstatic") {
      ctx.beginPath();
      ctx.arc(0, my - 4, expr === "smug" ? 9 : 11, 0.25, Math.PI - 0.25);
      ctx.stroke();
    } else if (expr === "panic" || expr === "shock" || expr === "disgust") {
      ctx.beginPath();
      ctx.ellipse(0, my + 2, 7.5, 6.5, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    } else if (expr === "nervous" || expr === "confused" || expr === "suspicious") {
      ctx.beginPath();
      ctx.moveTo(-9, my + 2);
      ctx.quadraticCurveTo(-3, my - 2, 3, my + 2);
      ctx.quadraticCurveTo(7, my + 4, 10, my);
      ctx.stroke();
    } else if (expr === "angry") {
      ctx.beginPath();
      ctx.arc(0, my + 9, 10, Math.PI + 0.35, Math.PI * 2 - 0.35);
      ctx.stroke();
    } else {
      // calm / deadpan
      ctx.beginPath();
      ctx.moveTo(-8, my + 1);
      ctx.lineTo(8, my + 1);
      ctx.stroke();
    }
    ctx.restore();
  }

  function drawSweatDrop(ctx, x, y, t) {
    const bob = Math.sin(t * 0.008) * 3;
    ctx.save();
    ctx.translate(x, y + bob);
    ctx.fillStyle = "#9AC8E0";
    ctx.strokeStyle = "#4A7288";
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(0, -10);
    ctx.quadraticCurveTo(8, 0, 6, 6);
    ctx.arc(0, 6, 6, 0, Math.PI);
    ctx.quadraticCurveTo(-8, 0, 0, -10);
    ctx.closePath();
    ctx.fill(); ctx.stroke();
    ctx.restore();
  }

  function drawArm(ctx, sx, sy, angle, len, sleeveColor, skinColor) {
    ctx.save();
    ctx.translate(sx, sy);
    ctx.rotate(angle);
    // Sleeve
    ctx.fillStyle = sleeveColor;
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2.4;
    roundRect(ctx, -10, -4, 20, len * 0.78, 9);
    ctx.fill(); ctx.stroke();
    // Hand
    ctx.fillStyle = skinColor;
    ctx.beginPath();
    ctx.arc(0, len * 0.80, 9.5, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
    ctx.restore();
  }

  function drawBaseBody(ctx, opts) {
    const {
      x, y, s = 1, t = 0, seed = 1,
      skin, shirt, shirtDark, pants,
      expr = "smile", talk = 0,
      leftArm = 0.25, rightArm = -0.25,
      tilt = 0, seated = false, sweat = false,
      hairFn, extraTorsoFn, extraHeadFn,
      noShadow = false,
    } = opts;

    const bob = seated ? Math.sin(t * 0.003 + seed) * 2.2 : Math.sin(t * 0.0035 + seed) * 3.0;
    const blink = shouldBlink(t, seed);

    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    if (!noShadow && !seated) drawShadow(ctx, 0, 128, 36, 9, 0.16);
    ctx.translate(0, bob);
    if (tilt) ctx.rotate(tilt);

    // Legs (if standing)
    if (!seated) {
      ctx.fillStyle = pants;
      ctx.strokeStyle = PALETTE.outline;
      ctx.lineWidth = 2.4;
      roundRect(ctx, -22, 54, 18, 66, 7); ctx.fill(); ctx.stroke();
      roundRect(ctx, 4, 54, 18, 66, 7); ctx.fill(); ctx.stroke();
      // Simple neat rounded shoes
      ctx.fillStyle = "#3A3F44";
      roundRect(ctx, -26, 112, 26, 15, 7); ctx.fill(); ctx.stroke();
      roundRect(ctx, 0, 112, 26, 15, 7); ctx.fill(); ctx.stroke();
    }

    // Arms behind/side torso
    drawArm(ctx, -31, 4, leftArm, 56, shirt, skin);
    drawArm(ctx, 31, 4, rightArm, 56, shirt, skin);

    // Torso
    roundRect(ctx, -32, -8, 64, 70, 20);
    ctx.fillStyle = shirt;
    ctx.fill();
    // Subtle shaded side
    ctx.save();
    ctx.clip();
    ctx.fillStyle = shirtDark || "rgba(0,0,0,0.08)";
    ctx.fillRect(10, -8, 24, 72);
    ctx.restore();
    roundRect(ctx, -32, -8, 64, 70, 20);
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2.5;
    ctx.stroke();

    if (extraTorsoFn) extraTorsoFn(ctx);

    // Neck
    roundRect(ctx, -9, -18, 18, 14, 5);
    ctx.fillStyle = skin;
    ctx.fill();
    ctx.stroke();

    // Head
    ctx.save();
    ctx.translate(0, -48);
    // Soft round ears
    ctx.fillStyle = skin;
    ctx.beginPath(); ctx.arc(-31, 2, 7, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.beginPath(); ctx.arc(31, 2, 7, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    // Face
    ctx.beginPath();
    ctx.ellipse(0, 0, 32, 34, 0, 0, Math.PI * 2);
    ctx.fillStyle = skin;
    ctx.fill();
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2.5;
    ctx.stroke();

    // Subtle warm cheek blush
    ctx.fillStyle = "rgba(216, 128, 118, 0.24)";
    ctx.beginPath(); ctx.ellipse(-18, 10, 6.5, 4, 0, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.ellipse(18, 10, 6.5, 4, 0, 0, Math.PI * 2); ctx.fill();

    // Hair / Hat
    if (hairFn) hairFn(ctx);

    drawEyes(ctx, -1, 12, expr, blink);
    drawMouth(ctx, 16, expr, talk);

    if (extraHeadFn) extraHeadFn(ctx);
    if (sweat || expr === "panic" || expr === "nervous") {
      drawSweatDrop(ctx, 24, -18, t);
    }
    ctx.restore();

    ctx.restore();
  }

  // Canon Adit from previous video: green shirt + black rounded cap/hair!
  function drawAdit(ctx, opts) {
    drawBaseBody(ctx, Object.assign({
      seed: 1,
      skin: PALETTE.skinAdit,
      shirt: PALETTE.aditShirt,
      shirtDark: PALETTE.aditShirtDark,
      pants: PALETTE.aditPants,
      hairFn(c) {
        c.fillStyle = "#292E32";
        c.beginPath();
        c.arc(0, -10, 32.5, Math.PI * 1.02, Math.PI * 1.98);
        c.closePath();
        c.fill();
        c.stroke();
      },
    }, opts));
  }

  // Padil: navy campus almamater, cream inner tee, ID lanyard, modern rounded glasses
  function drawPadil(ctx, opts) {
    drawBaseBody(ctx, Object.assign({
      seed: 2,
      skin: PALETTE.skinPadil,
      shirt: PALETTE.padilJacket,
      shirtDark: PALETTE.padilJacketDark,
      pants: PALETTE.padilPants,
      extraTorsoFn(c) {
        // Cream inner tee V
        c.fillStyle = PALETTE.padilTee;
        c.beginPath();
        c.moveTo(-12, -8); c.lineTo(12, -8); c.lineTo(8, 56); c.lineTo(-8, 56); c.closePath();
        c.fill();
        // Lanyard strap
        c.strokeStyle = PALETTE.padilLanyard;
        c.lineWidth = 3.2;
        c.beginPath();
        c.moveTo(-9, -8); c.lineTo(0, 26); c.lineTo(9, -8);
        c.stroke();
        // Small ID badge
        roundRect(c, -8, 25, 16, 20, 3);
        c.fillStyle = "#FAF8F3";
        c.fill();
        c.strokeStyle = PALETTE.outline;
        c.lineWidth = 1.5;
        c.stroke();
        c.fillStyle = PALETTE.padilLanyard;
        c.fillRect(-5, 29, 10, 4);
      },
      hairFn(c) {
        c.fillStyle = "#2E2A28";
        c.beginPath();
        c.arc(0, -11, 33, Math.PI * 0.98, Math.PI * 2.02);
        c.quadraticCurveTo(18, -22, 4, -18);
        c.quadraticCurveTo(-14, -24, -32, -8);
        c.closePath();
        c.fill();
        c.stroke();
      },
      extraHeadFn(c) {
        // Thin rounded glasses
        c.strokeStyle = "#3A4248";
        c.lineWidth = 2.4;
        c.beginPath(); c.arc(-12, -1, 9.5, 0, Math.PI * 2); c.stroke();
        c.beginPath(); c.arc(12, -1, 9.5, 0, Math.PI * 2); c.stroke();
        c.beginPath(); c.moveTo(-2.5, -1); c.lineTo(2.5, -1); c.stroke();
      },
    }, opts));
  }

  // Pak RT: warm sienna batik, black peci, neat mustache
  function drawPakRT(ctx, opts) {
    drawBaseBody(ctx, Object.assign({
      seed: 3,
      skin: PALETTE.skinRT,
      shirt: PALETTE.rtBatik,
      shirtDark: "#7F5438",
      pants: PALETTE.rtPants,
      extraTorsoFn(c) {
        // Subtle batik diamonds
        c.fillStyle = PALETTE.rtBatikMotif;
        for (const [bx, by] of [[-16, 12], [0, 22], [-14, 38], [12, 34], [10, 8]]) {
          c.beginPath();
          c.moveTo(bx, by - 5); c.lineTo(bx + 5, by); c.lineTo(bx, by + 5); c.lineTo(bx - 5, by);
          c.closePath();
          c.fill();
        }
      },
      hairFn(c) {
        // Side hair + black peci
        c.fillStyle = "#2E2E30";
        c.beginPath();
        c.arc(0, -14, 31, Math.PI * 1.0, Math.PI * 2.0);
        c.fill();
        roundRect(c, -29, -46, 58, 28, 6);
        c.fillStyle = "#2B2F33";
        c.fill();
        c.stroke();
      },
      extraHeadFn(c) {
        // Neat father mustache
        c.fillStyle = "#2E2E30";
        c.beginPath();
        c.ellipse(-6, 9, 7, 3.2, -0.15, 0, Math.PI * 2);
        c.ellipse(6, 9, 7, 3.2, 0.15, 0, Math.PI * 2);
        c.fill();
      },
    }, opts));
  }

  // Pak RW: ivory koko shirt, sage collar trim, tall peci, round glasses, dignified grayish mustache
  function drawPakRW(ctx, opts) {
    drawBaseBody(ctx, Object.assign({
      seed: 4,
      skin: PALETTE.skinRW,
      shirt: PALETTE.rwKoko,
      shirtDark: "#DCD5C6",
      pants: PALETTE.rwSarung,
      extraTorsoFn(c) {
        // Sage embroidered placket
        c.fillStyle = PALETTE.rwTrim;
        roundRect(c, -6, -8, 12, 46, 3);
        c.fill();
        c.fillStyle = "#F5F2EA";
        for (let by = 4; by <= 30; by += 12) {
          c.beginPath(); c.arc(0, by, 2.2, 0, Math.PI * 2); c.fill();
        }
      },
      hairFn(c) {
        // Distinguished tall peci
        roundRect(c, -30, -52, 60, 34, 6);
        c.fillStyle = "#2B2F33";
        c.fill();
        c.stroke();
        // Subtle gold rim
        c.fillStyle = "#CBB070";
        c.fillRect(-29, -24, 58, 3);
      },
      extraHeadFn(c) {
        // Round gold-rimmed glasses
        c.strokeStyle = "#8C744A";
        c.lineWidth = 2.4;
        c.beginPath(); c.arc(-12, -1, 10, 0, Math.PI * 2); c.stroke();
        c.beginPath(); c.arc(12, -1, 10, 0, Math.PI * 2); c.stroke();
        c.beginPath(); c.moveTo(-2, -1); c.lineTo(2, -1); c.stroke();
        // Grayish mustache
        c.fillStyle = "#6F6A64";
        c.beginPath();
        c.ellipse(-7, 9, 8.5, 3.6, -0.1, 0, Math.PI * 2);
        c.ellipse(7, 9, 8.5, 3.6, 0.1, 0, Math.PI * 2);
        c.fill();
      },
    }, opts));
  }

  // Ibu PKK (variant 1 = sage hijab, variant 2 = dusty-rose hijab)
  function drawIbuPKK(ctx, opts) {
    const v = opts.variant || 1;
    const hijab = v === 1 ? PALETTE.ibu1Hijab : PALETTE.ibu2Hijab;
    const top = v === 1 ? PALETTE.ibu1Top : PALETTE.ibu2Top;
    const skin = v === 1 ? PALETTE.skinIbu1 : PALETTE.skinIbu2;
    drawBaseBody(ctx, Object.assign({
      seed: 4 + v,
      skin,
      shirt: top,
      shirtDark: hijab,
      pants: "#5A5550",
      hairFn(c) {
        // Soft rounded hijab frame
        c.fillStyle = hijab;
        c.strokeStyle = PALETTE.outline;
        c.lineWidth = 2.4;
        c.beginPath();
        c.arc(0, -2, 37, Math.PI * 0.85, Math.PI * 2.15);
        c.quadraticCurveTo(36, 36, 20, 44);
        c.lineTo(-20, 44);
        c.quadraticCurveTo(-36, 36, -34, 10);
        c.closePath();
        c.fill();
        c.stroke();
        // Re-draw clean inner face opening
        c.beginPath();
        c.ellipse(0, 2, 26, 27, 0, 0, Math.PI * 2);
        c.fillStyle = skin;
        c.fill();
        c.stroke();
      },
    }, opts));
  }

  // Ojol Courier (muted sage helmet + jacket)
  function drawOjol(ctx, opts) {
    drawBaseBody(ctx, Object.assign({
      seed: 9,
      skin: PALETTE.skinAdit,
      shirt: PALETTE.ojolJacket,
      shirtDark: "#4B7859",
      pants: "#3E454C",
      hairFn(c) {
        c.fillStyle = PALETTE.ojolHelmet;
        c.strokeStyle = PALETTE.outline;
        c.lineWidth = 2.5;
        c.beginPath();
        c.arc(0, -6, 35, Math.PI * 0.92, Math.PI * 2.08);
        c.closePath();
        c.fill(); c.stroke();
        // Helmet visor band
        roundRect(c, -26, -15, 52, 8, 3);
        c.fillStyle = "#E6E8E4";
        c.fill();
      },
    }, opts));
  }

  // Warga Galatama (simple background angler silhouettes)
  function drawAngler(ctx, x, y, s, color, hatColor, wave) {
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);
    // Shirt
    roundRect(ctx, -20, -4, 40, 44, 12);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2;
    ctx.stroke();
    // Raised cheering arm
    drawArm(ctx, 18, 4, wave ? -2.4 : -0.5, 36, color, PALETTE.skinAdit);
    // Head
    ctx.fillStyle = PALETTE.skinAdit;
    ctx.beginPath(); ctx.arc(0, -24, 18, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    // Bucket hat
    ctx.fillStyle = hatColor;
    ctx.beginPath();
    ctx.ellipse(0, -34, 24, 6, 0, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
    roundRect(ctx, -14, -48, 28, 16, 6);
    ctx.fill(); ctx.stroke();
    ctx.restore();
  }

  // Cute ginger tabby cat (kucing oren!) for Balai RW
  function drawOrangeCat(ctx, x, y, s, t, seed, hopY) {
    ctx.save();
    ctx.translate(x, y - (hopY || 0));
    ctx.scale(s, s);
    const tailWag = Math.sin(t * 0.006 + seed) * 0.35;

    // Curved tail
    ctx.save();
    ctx.translate(18, 8);
    ctx.rotate(tailWag);
    ctx.strokeStyle = PALETTE.catOrange;
    ctx.lineWidth = 7;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.quadraticCurveTo(18, -14, 12, -28);
    ctx.stroke();
    ctx.restore();

    // Chubby body
    ctx.fillStyle = PALETTE.catOrange;
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.ellipse(0, 6, 20, 16, 0, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
    // Cream tummy patch
    ctx.fillStyle = PALETTE.catCream;
    ctx.beginPath();
    ctx.ellipse(-2, 10, 11, 9, 0, 0, Math.PI * 2);
    ctx.fill();
    // Head
    ctx.fillStyle = PALETTE.catOrange;
    ctx.beginPath();
    ctx.arc(-6, -12, 14, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
    // Ears
    for (const ex of [-16, 2]) {
      ctx.beginPath();
      ctx.moveTo(ex, -20); ctx.lineTo(ex + (ex < 0 ? -4 : 5), -32); ctx.lineTo(ex + 6, -21);
      ctx.closePath();
      ctx.fill(); ctx.stroke();
    }
    // Forehead stripes
    ctx.strokeStyle = PALETTE.catStripe;
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(-6, -24); ctx.lineTo(-6, -18);
    ctx.moveTo(-11, -22); ctx.lineTo(-9, -18);
    ctx.moveTo(-1, -22); ctx.lineTo(-3, -18);
    ctx.stroke();
    // Happy sniffing eyes + pink nose
    ctx.fillStyle = PALETTE.outline;
    ctx.beginPath(); ctx.arc(-11, -12, 2.2, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(-2, -12, 2.2, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#D4888C";
    ctx.beginPath(); ctx.arc(-6.5, -8, 2.2, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  }

  // Giant golden-olive carp (Ikan Baboon) with ARSIP RT paper right on its forehead!
  function drawGiantFish(ctx, x, y, s, t, showPaper) {
    const wag = Math.sin(t * 0.01) * 0.14;
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(s, s);

    // Tail fin
    ctx.save();
    ctx.translate(-86, 0);
    ctx.rotate(wag);
    ctx.fillStyle = "#7D8E60";
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.lineTo(-38, -32);
    ctx.quadraticCurveTo(-24, 0, -38, 32);
    ctx.closePath();
    ctx.fill(); ctx.stroke();
    ctx.restore();

    // Top dorsal fin
    ctx.fillStyle = "#7D8E60";
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    ctx.moveTo(-36, -34);
    ctx.quadraticCurveTo(0, -64, 34, -36);
    ctx.closePath();
    ctx.fill(); ctx.stroke();

    // Plump carp body
    ctx.beginPath();
    ctx.ellipse(0, 0, 92, 46, 0, 0, Math.PI * 2);
    ctx.fillStyle = PALETTE.fishBody;
    ctx.fill();
    // Golden shimmer belly
    ctx.save();
    ctx.clip();
    ctx.fillStyle = PALETTE.fishBelly;
    ctx.beginPath();
    ctx.ellipse(4, 32, 86, 28, 0, 0, Math.PI * 2);
    ctx.fill();
    // Soft scale arcs
    ctx.strokeStyle = "rgba(60, 74, 48, 0.25)";
    ctx.lineWidth = 1.8;
    for (let sx = -45; sx <= 25; sx += 22) {
      for (let sy = -18; sy <= 14; sy += 18) {
        ctx.beginPath();
        ctx.arc(sx, sy, 10, -Math.PI * 0.4, Math.PI * 0.4);
        ctx.stroke();
      }
    }
    ctx.restore();
    ctx.beginPath();
    ctx.ellipse(0, 0, 92, 46, 0, 0, Math.PI * 2);
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2.8;
    ctx.stroke();

    // Gill line + stunned round eye + plump lips
    ctx.beginPath();
    ctx.arc(38, 2, 24, Math.PI * 0.65, Math.PI * 1.35);
    ctx.stroke();
    ctx.fillStyle = "#FAF8F3";
    ctx.beginPath(); ctx.arc(54, -8, 10, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
    ctx.fillStyle = PALETTE.outline;
    ctx.beginPath(); ctx.arc(56, -8, 4.5, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#D4A36C";
    ctx.beginPath(); ctx.ellipse(88, 6, 8, 11, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

    // Wet folded proposal paper stuck right on the fish's forehead!
    if (showPaper) {
      global.STORY.props.drawProposalPaper(ctx, 56, -26, 0.62, { wet: true, rot: 0.16 });
    }
    ctx.restore();
  }

  global.STORY.characters = {
    drawAdit,
    drawPadil,
    drawPakRT,
    drawPakRW,
    drawIbuPKK,
    drawOjol,
    drawAngler,
    drawOrangeCat,
    drawGiantFish,
  };
})(window);
