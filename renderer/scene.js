// Deterministic timeline choreographer: smooth transitions, lip-sync, camera framing, zero overlaps
(function (global) {
  "use strict";
  const {
    PALETTE, FONT_BODY, FONT_DISPLAY,
    clamp, lerp, easeOutCubic, easeInOutCubic, easeOutBack,
    roundRect, drawPill, drawSubtitles,
    backgrounds, characters, props,
  } = global.STORY;

  const LOGICAL_W = 720;
  const LOGICAL_H = 1280;

  let STATE = {
    canvas: null,
    ctx: null,
    width: LOGICAL_W,
    height: LOGICAL_H,
    timeline: null,
    outroReady: false,
  };

  function getTalkEnergy(tMs, speaker, activeSeg) {
    if (!STATE.timeline || !activeSeg) return 0;
    if (activeSeg.speaker !== speaker) return 0;
    if (tMs < activeSeg.start_ms || tMs > activeSeg.end_ms) return 0;
    const env = STATE.timeline.envelope;
    if (!env || !env.length) {
      // Smooth preview fallback when opened before build_audio.py
      return 0.45 + 0.45 * Math.abs(Math.sin(tMs * 0.015));
    }
    const fps = STATE.timeline.envelope_fps || 60;
    const idx = Math.floor((tMs / 1000) * fps);
    if (idx < 0 || idx >= env.length) return 0;
    // Slight 3-tap smoothing so jaw motion is fluid, never jittery
    const a = env[Math.max(0, idx - 1)];
    const b = env[idx];
    const c = env[Math.min(env.length - 1, idx + 1)];
    return (a + b * 2 + c) * 0.25;
  }

  function findActiveSegment(tMs) {
    const segs = (STATE.timeline && STATE.timeline.segments) || [];
    // Jeda antar-dialog (pause_before) tetap milik segmen sebelumnya.
    for (let i = segs.length - 1; i >= 0; i--) {
      if (tMs >= segs[i].start_ms) {
        return { seg: segs[i], idx: i, prev: i > 0 ? segs[i - 1] : null };
      }
    }
    if (segs.length && tMs < segs[0].start_ms) {
      return { seg: null, idx: -1, prev: null, next: segs[0] };
    }
    return { seg: null, idx: segs.length, prev: segs[segs.length - 1] || null };
  }

  function applyCamera(ctx, cx, cy, zoom) {
    ctx.translate(LOGICAL_W / 2, LOGICAL_H / 2);
    ctx.scale(zoom, zoom);
    ctx.translate(-cx, -cy);
  }

  function drawTopHandle(ctx) {
    const handle = (STATE.timeline && STATE.timeline.handle) || "@bajabesi";
    ctx.save();
    roundRect(ctx, 26, 26, 134, 38, 19);
    ctx.fillStyle = "rgba(250, 248, 243, 0.86)";
    ctx.fill();
    ctx.strokeStyle = "rgba(47, 52, 55, 0.14)";
    ctx.lineWidth = 1.5;
    ctx.stroke();
    ctx.fillStyle = PALETTE.outline;
    ctx.font = `800 18px ${FONT_BODY}`;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(handle, 93, 46);
    ctx.restore();
  }

  // ---------------- SCENE 1–3 & 4B: KOLAM GALATAMA ---------------- //
  function renderGalatamaShot(ctx, tMs, seg, segPct) {
    const id = seg ? seg.id : "s01";
    const talkPadil = getTalkEnergy(tMs, "padil", seg);
    const talkAdit = getTalkEnergy(tMs, "adit", seg);
    const talkRT = getTalkEnergy(tMs, "pak_rt", seg);

    // Camera choreography per shot (smooth, restrained, easy to watch!)
    let camX = 360, camY = 640, zoom = 1.0;
    if (id === "s01") {
      zoom = lerp(1.0, 1.04, easeInOutCubic(segPct));
    } else if (id === "s02") {
      camX = 435; camY = 670; zoom = lerp(1.06, 1.12, easeOutCubic(segPct));
    } else if (id === "s03") {
      camX = 270; camY = 660; zoom = 1.08;
    } else if (id === "s07") {
      camX = 250; camY = 580; zoom = 1.06;
    } else if (id === "s09" || id === "s14") {
      camX = 430; camY = 675; zoom = 1.10;
    } else if (id === "s10" || id === "s13") {
      camX = 275; camY = 670; zoom = 1.09;
    } else if (id === "s11") {
      camX = 365; camY = 700; zoom = 1.10;
    } else if (id === "s24") {
      camX = 360; camY = 620; zoom = lerp(1.04, 1.12, easeInOutCubic(segPct));
    }

    // Water ripple states
    let ripple = null;
    if (id === "s07" || id === "s23") {
      ripple = { x: 150, y: 560, progress: ((tMs % 1400) / 1400) };
    } else if (id === "s15" && segPct > 0.78) {
      ripple = { x: 250, y: 550, progress: clamp((segPct - 0.78) / 0.25, 0, 1) };
    } else if (id === "s16") {
      ripple = { x: 245, y: 550, progress: ((tMs % 900) / 900) };
    } else if (id === "s21" || id === "s22") {
      ripple = { x: 245, y: 555, progress: ((tMs % 750) / 750) };
    }

    ctx.save();
    applyCamera(ctx, camX, camY, zoom);
    backgrounds.drawGalatamaBG(ctx, tMs, { ripple });

    // Background neighbor anglers along far pond bank
    const neighborCheer = (id === "s07" || id === "s21" || id === "s22" || id === "s23" || id === "s24");
    characters.drawAngler(ctx, 108, 404, 0.72, "#D1A65E", "#E6D6B8", neighborCheer);
    characters.drawAngler(ctx, 250, 404, 0.70, "#5F83A3", "#D8C5A0", neighborCheer);
    characters.drawAngler(ctx, 616, 404, 0.70, "#BD7A66", "#B7C2B0", id === "s23");

    // Neighbor's curved rod during strike callback
    if (id === "s06" || id === "s07" || id === "s10") {
      props.drawFishingRod(ctx, 128, 414, 152, 382, 22, 150, 560, true);
    }

    // Subtle Ojol courier arriving on right side deck during s09..s11
    if (id === "s09" || id === "s10" || id === "s11") {
      let ox = 640;
      if (id === "s11" && segPct < 0.45) ox = lerp(635, 595, easeOutCubic(segPct / 0.45));
      else if (id === "s11" && segPct >= 0.45) ox = lerp(595, 810, easeInOutCubic((segPct - 0.45) / 0.45));
      characters.drawOjol(ctx, {
        x: ox, y: 722, s: 0.85, t: tMs,
        expr: "smile", leftArm: -0.9, rightArm: 0.25,
      });
    }

    // ---- Main duo: Adit (left, green shirt) & Padil (right, navy almamater) ---- //
    const aditX = 232, aditY = 768;
    const padilX = 488, padilY = 768;

    let aditExpr = "smile", aditLArm = 0.25, aditRArm = -0.55, aditTilt = 0;
    let padilExpr = "smile", padilLArm = 0.45, padilRArm = -0.35, padilTilt = 0;
    let laptopClosed = 0;
    let showBagsOnDeck = true;

    if (id === "s02") {
      padilExpr = "smug"; padilLArm = -2.2 + Math.sin(tMs * 0.006) * 0.14; padilRArm = 0.35;
    } else if (id === "s03") {
      aditExpr = "nervous"; aditTilt = 0.04;
    } else if (id === "s04") {
      aditExpr = "suspicious"; aditRArm = -1.25;
    } else if (id === "s05") {
      padilExpr = "deadpan"; padilLArm = -1.75;
    } else if (id === "s06") {
      padilExpr = "shock"; padilLArm = -1.6;
      aditExpr = "nervous";
    } else if (id === "s08" || id === "s09") {
      padilExpr = "panic"; padilLArm = -2.0; padilRArm = -0.7;
      aditExpr = "nervous";
    } else if (id === "s10") {
      aditExpr = "panic"; aditRArm = -1.65 + Math.sin(tMs * 0.02) * 0.2;
      padilExpr = "panic"; padilLArm = -2.0;
    } else if (id === "s11") {
      padilExpr = "panic"; padilTilt = Math.sin(tMs * 0.015) * 0.05;
      padilLArm = -1.35; padilRArm = -1.45;
      aditExpr = "panic"; aditRArm = -1.1;
      showBagsOnDeck = false;
    } else if (id === "s12") {
      aditExpr = "calm"; aditRArm = -1.0;
      padilExpr = "nervous";
    } else if (id === "s13") {
      aditExpr = "confused"; aditRArm = -1.25; aditTilt = -0.05;
      padilExpr = "nervous";
    } else if (id === "s14") {
      padilExpr = "confident"; padilRArm = -1.85; padilLArm = 0.55;
      laptopClosed = easeOutCubic(clamp(segPct * 2.2, 0, 1));
      aditExpr = "confused";
    } else if (id === "s15") {
      aditExpr = "smile";
      aditRArm = segPct < 0.72 ? -1.1 : lerp(-1.1, -2.1, easeOutCubic((segPct - 0.72) / 0.25));
      laptopClosed = 1;
    } else if (id === "s16" || id === "s21") {
      aditExpr = "shock"; aditTilt = -0.14; aditLArm = -0.9; aditRArm = -1.4;
      padilExpr = "shock"; laptopClosed = 1;
    } else if (id === "s22") {
      aditExpr = "ecstatic"; aditTilt = -0.18; aditLArm = -2.3; aditRArm = -1.4;
      padilExpr = "smile"; padilLArm = -1.5; laptopClosed = 1;
    } else if (id === "s23") {
      aditExpr = "ecstatic"; aditTilt = -0.15;
      padilExpr = "confident"; padilLArm = -1.2; laptopClosed = 1;
    } else if (id === "s24") {
      aditExpr = "shock"; aditLArm = -0.6; aditRArm = 0.6;
      padilExpr = "deadpan"; padilLArm = -1.35; padilRArm = 0.35; laptopClosed = 1;
    }

    // Draw Padil
    characters.drawPadil(ctx, {
      x: padilX, y: padilY, s: 1.02, t: tMs,
      expr: padilExpr, talk: talkPadil,
      leftArm: padilLArm, rightArm: padilRArm,
      tilt: padilTilt,
      sweat: (id === "s08" || id === "s09" || id === "s10" || id === "s11" || id === "s13"),
    });

    // Small wooden spoon held in s05
    if (id === "s05") {
      props.drawSpoon(ctx, padilX - 42, padilY - 12, -0.35);
    }

    // Laptop on neat crate next to Padil (closes in s14!)
    if (id !== "s24") {
      ctx.fillStyle = "#8C6F52";
      roundRect(ctx, padilX + 42, padilY + 34, 88, 56, 6);
      ctx.fill();
      ctx.strokeStyle = PALETTE.outlineSoft; ctx.lineWidth = 2; ctx.stroke();
      props.drawLaptop(ctx, padilX + 86, padilY + 26, 0.92, laptopClosed);
    }

    // Bait basin (baskom) between Adit & Padil
    ctx.save();
    ctx.fillStyle = "#6C97AA";
    ctx.strokeStyle = PALETTE.outline;
    ctx.lineWidth = 2.2;
    ctx.beginPath();
    ctx.ellipse(360, 868, 42, 16, 0, 0, Math.PI * 2);
    ctx.fill(); ctx.stroke();
    ctx.fillStyle = "#B39268";
    ctx.beginPath();
    ctx.ellipse(360, 864, 34, 10, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();

    // Two identical black kresek bags on deck (clearly labeled briefly ONLY during swap reveal s11!)
    if (showBagsOnDeck && (id === "s01" || id === "s02" || id === "s03" || id === "s04" || id === "s05" || id === "s06" || id === "s07" || id === "s08" || id === "s09" || id === "s10")) {
      props.drawKresek(ctx, 415, 868, 0.85, { shadow: true });
      props.drawKresek(ctx, 560, 868, 0.85, { shadow: true });
    }
    if (id === "s11") {
      // Crystal clear visual swap! Left bag -> Ojol (right), Right bag -> Adit (left)
      const p1 = easeInOutCubic(clamp(segPct / 0.45, 0, 1));
      const p2 = easeInOutCubic(clamp((segPct - 0.35) / 0.50, 0, 1));
      const bagUmpanX = lerp(420, 566, p1);
      const bagUmpanY = lerp(860, 756, p1) - Math.sin(p1 * Math.PI) * 62;
      const bagPropX = lerp(552, 276, p2);
      const bagPropY = lerp(860, 776, p2) - Math.sin(p2 * Math.PI) * 88;

      props.drawKresek(ctx, bagUmpanX, bagUmpanY, 0.88, { tag: "UMPAN & ESSEN", tagBg: "#4B7A58" });
      props.drawKresek(ctx, bagPropX, bagPropY, 0.88, { tag: "PROPOSAL RT", tagBg: "#9B564A" });
    }

    // Draw Adit (canon green shirt!)
    characters.drawAdit(ctx, {
      x: aditX, y: aditY, s: 1.02, t: tMs,
      expr: aditExpr, talk: talkAdit,
      leftArm: aditLArm, rightArm: aditRArm,
      tilt: aditTilt,
      sweat: (id === "s03" || id === "s10" || id === "s13"),
    });

    // Adit's fishing rod choreography
    if (id !== "s24") {
      const rodBend = (id === "s16" || id === "s21" || id === "s22" || id === "s23")
        ? 46 + Math.sin(tMs * 0.03) * 14
        : 6;
      const tipX = (id === "s15" && segPct < 0.72) ? 202 : 258;
      const tipY = (id === "s16" || id === "s21" || id === "s22" || id === "s23") ? 610 : 548;
      const lineX = (id === "s15" && segPct < 0.75) ? 215 : 245;
      const lineY = (id === "s16" || id === "s21" || id === "s22" || id === "s23")
        ? 585
        : (id === "s15" && segPct < 0.75 ? 690 : 550);
      props.drawFishingRod(ctx, aditX + 34, aditY + 12, tipX, tipY, rodBend, lineX, lineY, true);
    }

    // Proposal paper held by Adit + zoomed insert card in s12..s13
    if (id === "s12" || id === "s13") {
      props.drawKresek(ctx, 290, 868, 0.80, { open: true, shadow: true });
      props.drawProposalPaper(ctx, aditX + 60, aditY - 10, 0.72, { wet: true, rot: 0.14 });
      // Crisp floating zoom inset card (keeps paper legible!)
      const pop = easeOutBack(clamp(segPct * 3.0, 0, 1));
      ctx.save();
      ctx.translate(152, 520);
      ctx.scale(pop, pop);
      roundRect(ctx, -84, -96, 168, 192, 16);
      ctx.fillStyle = "rgba(255,253,248,0.96)";
      ctx.fill();
      ctx.strokeStyle = PALETTE.outline;
      ctx.lineWidth = 2.6;
      ctx.stroke();
      props.drawProposalPaper(ctx, 0, -2, 1.55, { wet: true, rot: -0.04 });
      ctx.restore();
    }

    // Hero Reveal in s24: Giant Ikan Baboon in Padil's green mesh serokan with ARSIP RT paper on forehead!
    if (id === "s24") {
      const lift = easeOutCubic(clamp(segPct * 2.2, 0, 1));
      const fishY = lerp(690, 560, lift);
      props.drawSerokan(ctx, padilX - 36, padilY + 26, 360, fishY + 14, 126);
      characters.drawGiantFish(ctx, 355, fishY, 1.38, tMs, true);
      // Clean magnified badge confirming ARSIP RT stamp clearly!
      if (segPct > 0.35) {
        const zPop = easeOutBack(clamp((segPct - 0.35) * 3.5, 0, 1));
        ctx.save();
        ctx.translate(548, 360);
        ctx.scale(zPop, zPop);
        roundRect(ctx, -96, -104, 192, 208, 18);
        ctx.fillStyle = "rgba(255,253,248,0.97)";
        ctx.fill();
        ctx.strokeStyle = PALETTE.stampRed;
        ctx.lineWidth = 3.5;
        ctx.stroke();
        props.drawProposalPaper(ctx, 0, -10, 1.65, { wet: true, rot: 0.08 });
        drawPill(ctx, "DI JIDAT IKAN!", 0, 82, { bg: PALETTE.stampRed, fg: "#FAF8F3", fontSize: 13, height: 26, px: 10 });
        ctx.restore();
      }
    }

    ctx.restore(); // end camera transform

    // ---- Screen-space overlays (safe zones above subtitle dock!) ---- //
    if (id === "s01") {
      const a = easeOutCubic(clamp(segPct * 3.5, 0, 1)) * (1 - clamp((segPct - 0.85) / 0.15, 0, 1));
      ctx.save();
      ctx.globalAlpha = a;
      drawPill(ctx, "KISAH PADIL  •  RW 08", 360, 178, {
        bg: "rgba(61, 90, 115, 0.92)", fg: "#FAF8F3",
        font: `900 26px ${FONT_DISPLAY}`, height: 54, px: 28,
        stroke: "rgba(255,255,255,0.45)", lineWidth: 2.5,
      });
      ctx.restore();
    }

    if (id === "s02") {
      // Timed subtle identity badges matching Padil's exact intro
      const tags = [
        [0.10, 0.36, "MABA BOJONGGEDE", "#3D5A73"],
        [0.42, 0.68, "ANAK KETUA RT 08", "#8C5D3F"],
        [0.74, 0.98, "CADDY GALATAMA", "#3F8251"],
      ];
      for (const [a, b, txt, bg] of tags) {
        if (segPct >= a && segPct <= b) {
          const pop = easeOutBack(clamp((segPct - a) / 0.06, 0, 1));
          ctx.save();
          ctx.translate(360, 212);
          ctx.scale(pop, pop);
          drawPill(ctx, txt, 0, 0, { bg, fg: "#FAF8F3", fontSize: 19, height: 42, px: 22 });
          ctx.restore();
        }
      }
    }

    if (id === "s03" || id === "s04") {
      const bAlpha = id === "s03" ? easeOutCubic(clamp((segPct - 0.35) / 0.25, 0, 1)) : 0.85;
      props.drawDrillFlashback(ctx, 180, 420, 1.05, bAlpha);
    }

    if (id === "s06") {
      const pAlpha = easeOutCubic(clamp((segPct - 0.28) / 0.20, 0, 1));
      props.drawPhoneCallCard(ctx, 512, 224, 1.04, pAlpha, tMs, "BOKAP (RT)");
    }

    if (id === "s07") {
      const pop = easeOutBack(clamp(segPct * 4, 0, 1));
      props.drawComicPop(ctx, "STRIKE!", 215, 290, pop, { fill: PALETTE.stickerYellow, rot: -0.10, fontSize: 54 });
    }

    if (id === "s08" || id === "s09") {
      // Soft rounded phone-call inset card showing Pak RT speaking!
      ctx.save();
      roundRect(ctx, 434, 134, 248, 232, 22);
      ctx.fillStyle = PALETTE.wallCream;
      ctx.fill();
      ctx.strokeStyle = "#8C5D3F";
      ctx.lineWidth = 4;
      ctx.stroke();
      ctx.save();
      ctx.beginPath();
      roundRect(ctx, 438, 138, 240, 224, 18);
      ctx.clip();
      characters.drawPakRT(ctx, {
        x: 558, y: 294, s: 1.02, t: tMs,
        expr: "angry", talk: talkRT,
        leftArm: -1.1, rightArm: 0.4, seated: true, noShadow: true,
      });
      ctx.restore();
      drawPill(ctx, "TELEPON: PAK RT", 558, 366, { bg: "#8C5D3F", fg: "#FAF8F3", fontSize: 13, height: 28, px: 14 });
      ctx.restore();
    }

    if (id === "s15" && segPct > 0.85) {
      props.drawComicPop(ctx, "PLOP!", 270, 465, easeOutBack((segPct - 0.85) * 6.5), { fill: "#DCECF4", fontSize: 40, rot: 0.06 });
    }

    if (id === "s22") {
      const pop = easeOutBack(clamp(segPct * 4.5, 0, 1));
      props.drawComicPop(ctx, "BABOON!", 360, 265, pop, { fill: PALETTE.stickerYellow, fontSize: 66, rot: -0.06 });
    }
  }

  // ---------------- SCENE 4A & 5A: BALAI RW 08 ---------------- //
  function renderBalaiRWShot(ctx, tMs, seg, segPct) {
    const id = seg ? seg.id : "s17";
    const talkRT = getTalkEnergy(tMs, "pak_rt", seg);
    const talkRW = getTalkEnergy(tMs, "pak_rw", seg);
    const talkIbu1 = getTalkEnergy(tMs, "ibu_pkk_1", seg);
    const talkIbu2 = getTalkEnergy(tMs, "ibu_pkk_2", seg);

    let camX = 360, camY = 630, zoom = 1.0;
    let tableBounce = 0;
    if (id === "s19") {
      camX = 360; camY = 685; zoom = lerp(1.0, 1.12, easeOutCubic(segPct));
    } else if (id === "s26" || id === "s28") {
      camX = 240; camY = 650; zoom = 1.08;
      if (id === "s28" && segPct < 0.22) tableBounce = Math.sin(segPct / 0.22 * Math.PI) * 9;
    }

    ctx.save();
    applyCamera(ctx, camX, camY, zoom);
    backgrounds.drawBalaiRWBG(ctx, tMs);

    // Character moods across Balai RW beats
    const opened = (id === "s19" && segPct > 0.65) || id === "s20a" || id === "s20b" || id === "s25" || id === "s26" || id === "s27" || id === "s28";
    const eureka = id === "s28";
    const chaos = id === "s20a" || id === "s20b";

    // Pak RW seated left
    characters.drawPakRW(ctx, {
      x: 162, y: 690 + (id === "s25" ? 10 : 0), s: 0.98, t: tMs,
      expr: eureka ? "eureka" : (id === "s26" || id === "s25" ? "intrigued" : (chaos ? "shock" : "smile")),
      talk: talkRW,
      tilt: id === "s25" ? 0.16 * Math.sin(clamp(segPct * 1.4, 0, 1) * Math.PI) : 0,
      leftArm: eureka ? -1.4 : 0.28,
      rightArm: eureka ? -1.1 : -0.35,
      seated: true,
    });

    // Pak RT standing center
    characters.drawPakRT(ctx, {
      x: 360, y: 678, s: 1.0, t: tMs,
      expr: id === "s18" ? "proud" : (chaos || id === "s27" ? "confused" : (eureka ? "smile" : "smile")),
      talk: talkRT,
      leftArm: id === "s18" ? -1.2 : 0.35,
      rightArm: id === "s18" ? 0.2 : -0.35,
      sweat: (chaos || id === "s27"),
      seated: true,
    });

    // Ibu-ibu PKK seated right (distinct sage & dusty-rose hijabs!)
    characters.drawIbuPKK(ctx, {
      x: 526, y: 696, s: 0.90, t: tMs, variant: 1,
      expr: chaos || id === "s25" ? "shock" : (eureka ? "confused" : "smile"),
      talk: talkIbu1,
      leftArm: chaos ? -1.6 + Math.sin(tMs * 0.02) * 0.25 : 0.3,
      rightArm: -0.25,
      seated: true,
    });
    characters.drawIbuPKK(ctx, {
      x: 618, y: 702, s: 0.88, t: tMs, variant: 2,
      expr: chaos ? "disgust" : (eureka ? "smile" : "smile"),
      talk: talkIbu2,
      leftArm: chaos ? -1.9 + Math.cos(tMs * 0.024) * 0.3 : 0.25,
      rightArm: -0.25,
      seated: true,
    });

    // Foreground table + kresek bag
    backgrounds.drawBalaiTable(ctx, tableBounce);
    props.drawKresek(ctx, 360, 720 + tableBounce, 0.95, { open: opened, shadow: true });

    // 3 cute orange tabby cats (kucing oren!) hop onto the table when kresek opens!
    if (opened) {
      const hopP = id === "s19" ? clamp((segPct - 0.65) / 0.35, 0, 1) : 1;
      const hopArc = id === "s19" ? Math.sin(hopP * Math.PI) * 58 : 0;
      const cats = [
        [278, 726 + tableBounce, 0.86, 1],
        [442, 726 + tableBounce, 0.82, 2],
        [314, 738 + tableBounce, 0.72, 3],
      ];
      for (const [cx, cy, cs, seed] of cats) {
        ctx.save();
        ctx.globalAlpha = easeOutCubic(hopP);
        characters.drawOrangeCat(ctx, cx, cy, cs, tMs, seed, hopArc);
        ctx.restore();
      }
    }

    // Soft sage aroma cloud vs warm golden sparkles when Pak RW shouts EUREKA!
    if (opened && !eureka) {
      const mistStr = id === "s25" || id === "s26" || id === "s27" ? 0.52 : 0.90;
      props.drawAromaCloud(ctx, 360, 682, tMs, mistStr);
    }
    if (eureka) {
      props.drawGoldenSparkles(ctx, 360, 650, tMs, 1.0);
    }

    ctx.restore();

    // Crisp ingredient icon badges in s26 ("amis tengiri, manis duren, kopi saset")
    if (id === "s26") {
      const items = [
        [0.10, "TENGIRI", 180, "#5F939D"],
        [0.36, "DUREN", 360, "#B89A4B"],
        [0.64, "KOPI SASET", 540, "#6F5342"],
      ];
      for (const [at, txt, px, bg] of items) {
        if (segPct >= at) {
          const p = easeOutBack(clamp((segPct - at) * 4, 0, 1));
          ctx.save();
          ctx.translate(px, 286);
          ctx.scale(p, p);
          drawPill(ctx, txt, 0, 0, { bg, fg: "#FAF8F3", fontSize: 16, height: 36, px: 18 });
          ctx.restore();
        }
      }
    }

    if (id === "s28") {
      const pop = easeOutBack(clamp(segPct * 3.5, 0, 1));
      props.drawComicPop(ctx, "JUARA!", 360, 260, pop, { fill: PALETTE.stickerYellow, fontSize: 60, rot: -0.05 });
    }
  }

  // ---------------- SCENE 5B: TERAS RUMAH PAK RT (GOLDEN MORNING) ---------------- //
  function renderTerasRTShot(ctx, tMs, seg, segPct) {
    const id = seg ? seg.id : "s29";
    const talkRT = getTalkEnergy(tMs, "pak_rt", seg);
    const talkPadil = getTalkEnergy(tMs, "padil", seg);
    const doorOpen = id === "s29" ? lerp(0.15, 0.72, easeOutCubic(clamp(segPct * 2, 0, 1))) : 0.85;

    ctx.save();
    backgrounds.drawTerasRTBG(ctx, tMs, { doorOpen });

    // Five neat labeled amber bottles on side table ("ESSEN RW 08")
    for (let i = 0; i < 5; i++) {
      props.drawEssenBottle(ctx, 488 + i * 35, 720, 0.80, "ESSEN");
    }

    // Pak RT peeking playfully from the open sage doorway
    characters.drawPakRT(ctx, {
      x: 214, y: 650, s: 0.96, t: tMs,
      expr: id === "s30" ? "playful" : "smile",
      talk: talkRT,
      leftArm: 0.25,
      rightArm: id === "s30" ? -1.45 : -0.35,
    });

    // Padil standing calmly holding folders with double warning stickers
    characters.drawPadil(ctx, {
      x: 356, y: 678, s: 1.0, t: tMs,
      expr: id === "s31" ? "deadpan" : "smile",
      talk: talkPadil,
      leftArm: id === "s31" ? -0.95 : -0.35,
      rightArm: id === "s31" ? 0.95 : 0.35,
    });

    // Neat red proposal folder(s) with crisp yellow sticker: HATI-HATI: AMIS
    if (id === "s31") {
      props.drawRedFolder(ctx, 316, 700, 0.76, { doubleSticker: true, rot: -0.09 });
      props.drawRedFolder(ctx, 398, 696, 0.76, { doubleSticker: true, rot: 0.11 });
    } else {
      props.drawRedFolder(ctx, 380, 706, 0.80, { sticker: true, rot: 0.06 });
    }

    ctx.restore();

    // Subtle badge "ADMIN ESSEN RW 08" in s29 + zoomed sticker card in s30..s31
    if (id === "s29" && segPct > 0.35) {
      const pop = easeOutBack(clamp((segPct - 0.35) * 3.5, 0, 1));
      ctx.save();
      ctx.translate(360, 198);
      ctx.scale(pop, pop);
      drawPill(ctx, "ADMIN ESSEN RESMI RW 08", 0, 0, {
        bg: "#3D5A73", fg: "#FAF8F3", fontSize: 18, height: 42, px: 22,
      });
      ctx.restore();
    }

    if (id === "s30" || id === "s31") {
      const p = id === "s30" ? easeOutBack(clamp((segPct - 0.25) * 3.5, 0, 1)) : 1;
      if (p > 0.02) {
        ctx.save();
        ctx.translate(556, 260);
        ctx.scale(p, p);
        roundRect(ctx, -96, -108, 192, 216, 18);
        ctx.fillStyle = "rgba(255,253,248,0.97)";
        ctx.fill();
        ctx.strokeStyle = PALETTE.outline;
        ctx.lineWidth = 2.6;
        ctx.stroke();
        props.drawRedFolder(ctx, 0, 2, 1.38, { sticker: true, doubleSticker: id === "s31", rot: -0.04 });
        ctx.restore();
      }
    }
  }

  function drawSceneByName(ctx, sceneName, tMs, seg, segPct) {
    if (sceneName === "balai_rw") renderBalaiRWShot(ctx, tMs, seg, segPct);
    else if (sceneName === "teras_rt") renderTerasRTShot(ctx, tMs, seg, segPct);
    else renderGalatamaShot(ctx, tMs, seg, segPct);
  }

  function drawOutroCard(ctx, alpha) {
    ctx.save();
    ctx.globalAlpha = alpha;
    // Soft warm parchment closing card (bright, classy, matches story mood!)
    const bg = ctx.createLinearGradient(0, 0, 0, LOGICAL_H);
    bg.addColorStop(0, "#EFEAE0");
    bg.addColorStop(1, "#DCE5DC");
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, LOGICAL_W, LOGICAL_H);

    // Subtle decorative emblem ring
    ctx.strokeStyle = "rgba(61, 90, 115, 0.14)";
    ctx.lineWidth = 3;
    ctx.beginPath(); ctx.arc(360, 560, 210, 0, Math.PI * 2); ctx.stroke();

    drawPill(ctx, "TAMAT  •  EPISODE RW 08", 360, 440, {
      bg: "#48655A", fg: "#FAF8F3", fontSize: 18, height: 40, px: 24,
    });

    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = PALETTE.outline;
    ctx.font = `900 58px ${FONT_DISPLAY}`;
    ctx.fillText("KISAH PADIL", 360, 540);

    ctx.fillStyle = "#52606B";
    ctx.font = `700 24px ${FONT_BODY}`;
    ctx.fillText("Admin Essen Resmi RW 08", 360, 608);

    // Clean persistent creator credit pill
    drawPill(ctx, "dibuat bajabesi", 360, 740, {
      bg: "#3D5A73", fg: "#FAF8F3", font: `800 22px ${FONT_BODY}`, height: 48, px: 28,
    });

    ctx.restore();
  }

  function renderFrame(tMs) {
    const ctx = STATE.ctx;
    if (!ctx) return;
    ctx.save();
    ctx.setTransform(STATE.width / LOGICAL_W, 0, 0, STATE.height / LOGICAL_H, 0, 0);
    ctx.clearRect(0, 0, LOGICAL_W, LOGICAL_H);

    const tl = STATE.timeline;
    const outroStart = tl ? tl.outro_start_ms : 999999;

    const info = findActiveSegment(tMs);
    const activeSeg = info.seg || info.next || info.prev;
    const segDur = activeSeg ? Math.max(1, activeSeg.end_ms + activeSeg.pause_after_ms - activeSeg.start_ms) : 1;
    const segPct = activeSeg ? clamp((tMs - activeSeg.start_ms) / segDur, 0, 1) : 0;
    const curScene = activeSeg ? activeSeg.scene : "galatama";

    // Smooth crossfade / directional slide when switching scenes (380ms!)
    const transMs = 380;
    const inTrans = info.seg && info.prev && info.prev.scene !== info.seg.scene && (tMs - info.seg.start_ms) < transMs;
    if (inTrans) {
      const p = easeInOutCubic((tMs - info.seg.start_ms) / transMs);
      const tType = info.seg.transition_in || "fade";
      if (tType === "slide_left") {
        ctx.save(); ctx.translate(-LOGICAL_W * p, 0);
        drawSceneByName(ctx, info.prev.scene, tMs, info.prev, 1);
        ctx.restore();
        ctx.save(); ctx.translate(LOGICAL_W * (1 - p), 0);
        drawSceneByName(ctx, curScene, tMs, info.seg, segPct);
        ctx.restore();
      } else if (tType === "slide_right") {
        ctx.save(); ctx.translate(LOGICAL_W * p, 0);
        drawSceneByName(ctx, info.prev.scene, tMs, info.prev, 1);
        ctx.restore();
        ctx.save(); ctx.translate(-LOGICAL_W * (1 - p), 0);
        drawSceneByName(ctx, curScene, tMs, info.seg, segPct);
        ctx.restore();
      } else {
        drawSceneByName(ctx, info.prev.scene, tMs, info.prev, 1);
        ctx.save(); ctx.globalAlpha = p;
        drawSceneByName(ctx, curScene, tMs, info.seg, segPct);
        ctx.restore();
      }
    } else {
      drawSceneByName(ctx, curScene, tMs, activeSeg, segPct);
    }

    // Top-left watermark handle (subtle & consistent)
    if (tMs < outroStart + 300) {
      drawTopHandle(ctx);
    }

    // Fixed zero-jump subtitle dock
    if (info.seg && tMs < outroStart) {
      drawSubtitles(ctx, info.seg, tMs);
    }

    // Gentle outro card fade-in ("dibuat bajabesi")
    if (tMs >= outroStart) {
      const a = easeOutCubic(clamp((tMs - outroStart) / 650, 0, 1));
      drawOutroCard(ctx, a);
    }

    ctx.restore();
  }

  function setRenderConfig(cfg) {
    STATE.width = cfg.width || LOGICAL_W;
    STATE.height = cfg.height || LOGICAL_H;
    if (STATE.canvas) {
      STATE.canvas.width = STATE.width;
      STATE.canvas.height = STATE.height;
    }
  }

  function setTimeline(tl) {
    STATE.timeline = tl;
  }

  function initRenderer(canvas) {
    STATE.canvas = canvas;
    STATE.ctx = canvas.getContext("2d", { alpha: false });
    canvas.width = STATE.width;
    canvas.height = STATE.height;
  }

  global.STORY.initRenderer = initRenderer;
  global.setRenderConfig = setRenderConfig;
  global.setTimeline = setTimeline;
  global.renderFrame = renderFrame;
})(window);
