(() => {
  const DEMO_URL = 'https://example.com/studio-demo';
  const PRESETS = {
    'Studio Rose': {
      foreground: '#D6337A', background: '#FFFFFF', module_shape: 'soft', module_roundness: 85,
      finder_shape: 'squircle', finder_inner_shape: 'squircle', finder_center_shape: 'squircle',
      alignment_style: 'default', gradient_enabled: false, gradient_color_2: '#6D28D9',
    },
    'Berry Fade': {
      foreground: '#D6337A', background: '#FFFFFF', module_shape: 'soft', module_roundness: 90,
      finder_shape: 'squircle', finder_inner_shape: 'squircle', finder_center_shape: 'circle',
      alignment_style: 'default', gradient_enabled: true, gradient_color_2: '#6D28D9',
    },
    'Minimal Rounded': {
      foreground: '#111827', background: '#FFFFFF', module_shape: 'rounded', module_roundness: 65,
      finder_shape: 'rounded', finder_inner_shape: 'rounded', finder_center_shape: 'rounded',
      alignment_style: 'default', gradient_enabled: false, gradient_color_2: '#374151',
    },
    'Soft Dots': {
      foreground: '#5B21B6', background: '#FFFFFF', module_shape: 'circle', module_roundness: 100,
      finder_shape: 'circle', finder_inner_shape: 'circle', finder_center_shape: 'circle',
      alignment_style: 'dots', gradient_enabled: false, gradient_color_2: '#D6337A',
    },
    'Classy Leaf': {
      foreground: '#047857', background: '#FFFFFF', module_shape: 'rounded-rect', module_roundness: 80,
      finder_shape: 'squircle', finder_inner_shape: 'squircle', finder_center_shape: 'circle',
      alignment_style: 'rounded', gradient_enabled: false, gradient_color_2: '#0F766E',
    },
    'Vertical Flow': {
      foreground: '#3730A3', background: '#FFFFFF', module_shape: 'vertical-pill', module_roundness: 80,
      finder_shape: 'rounded', finder_inner_shape: 'rounded', finder_center_shape: 'rounded',
      alignment_style: 'default', gradient_enabled: false, gradient_color_2: '#7C3AED',
    },
    'Classic Mono': {
      foreground: '#111111', background: '#FFFFFF', module_shape: 'square', module_roundness: 0,
      finder_shape: 'square', finder_inner_shape: 'square', finder_center_shape: 'square',
      alignment_style: 'default', gradient_enabled: false, gradient_color_2: '#111111',
    },
    'Midnight': {
      foreground: '#FFFFFF', background: '#0F172A', module_shape: 'soft', module_roundness: 80,
      finder_shape: 'squircle', finder_inner_shape: 'squircle', finder_center_shape: 'squircle',
      alignment_style: 'default', gradient_enabled: false, gradient_color_2: '#E879F9',
    },
  };

  const form = document.querySelector('#qr-form');
  const dataInput = document.querySelector('#data');
  const clearDataBtn = document.querySelector('#clear-data');
  const previewStage = document.querySelector('#preview-stage');
  const previewImage = document.querySelector('#preview-image');
  const emptyPreview = document.querySelector('#empty-preview');
  const loadingPill = document.querySelector('#loading-pill');
  const statusCard = document.querySelector('#status-card');
  const statusTitle = document.querySelector('#scan-status');
  const statusMessage = document.querySelector('#scan-message');
  const metaChips = document.querySelector('#meta-chips');
  const metaContrast = document.querySelector('#meta-contrast');
  const metaVersion = document.querySelector('#meta-version');
  const formError = document.querySelector('#form-error');
  const downloadBtn = document.querySelector('#download');
  const downloadSvgBtn = document.querySelector('#download-svg');
  const copyPngBtn = document.querySelector('#copy-png');
  const openLightboxBtn = document.querySelector('#open-lightbox');
  const downloadSize = document.querySelector('#download-size');
  const downloadHint = document.querySelector('#download-hint');
  const tabIndicator = document.querySelector('#tab-indicator');

  const safeHex = v => /^#[0-9a-f]{6}$/i.test(v.trim());
  const byId = id => document.getElementById(id);
  const hasGsap = () => typeof window.gsap !== 'undefined';

  let timer = null;
  let controller = null;
  let reqId = 0;
  let canDownload = false;
  let lastBlobUrl = null;
  let syncCorners = true;
  let reduceMotion = false;

  // ---------- GSAP Setup (respects prefers-reduced-motion) ----------
  if (hasGsap()) {
    const mm = gsap.matchMedia();
    mm.add(
      {
        motion: '(prefers-reduced-motion: no-preference)',
        reduce: '(prefers-reduced-motion: reduce)',
      },
      ctx => {
        reduceMotion = ctx.conditions.reduce;
        if (ctx.conditions.reduce) return;

        gsap.defaults({ ease: 'power3.out' });
        const tl = gsap.timeline({ defaults: { duration: 0.68 } });
        tl.from('.anim-top', { y: -12, autoAlpha: 0, duration: 0.5 })
          .from('.hero-art-wrap', { scale: 1.015, y: 14, autoAlpha: 0, duration: 0.72 }, '-=0.35')
          .from('.hero-copy > *', { y: 14, autoAlpha: 0, stagger: 0.08, duration: 0.58 }, '-=0.5')
          .from('.anim-card', { y: 18, autoAlpha: 0, stagger: 0.09, duration: 0.62 }, '-=0.45');

        // Gentle starburst rotation on hover
        const star = document.querySelector('.brand-star');
        document.querySelector('.brand')?.addEventListener('mouseenter', () => {
          gsap.to(star, { rotation: '+=90', duration: 0.55, ease: 'power2.out', overwrite: 'auto' });
        });

        // Subtle tactile tilt on QR preview stage hover (desktop)
        const stage = previewStage;
        const setRx = gsap.quickTo(stage, 'rotationX', { duration: 0.4, ease: 'power2.out' });
        const setRy = gsap.quickTo(stage, 'rotationY', { duration: 0.4, ease: 'power2.out' });
        stage.style.transformPerspective = '900px';
        stage.addEventListener('pointermove', e => {
          const rect = stage.getBoundingClientRect();
          const px = (e.clientX - rect.left) / rect.width - 0.5;
          const py = (e.clientY - rect.top) / rect.height - 0.5;
          setRx(-py * 4.5);
          setRy(px * 4.5);
        });
        stage.addEventListener('pointerleave', () => {
          setRx(0);
          setRy(0);
        });
      }
    );
  }

  function animateTabIndicator(btn, immediate = false) {
    if (!tabIndicator || !btn) return;
    const x = btn.offsetLeft - 6;
    const width = btn.offsetWidth;
    if (hasGsap() && !reduceMotion && !immediate) {
      gsap.to(tabIndicator, { x, width, duration: 0.34, ease: 'power3.out', overwrite: 'auto' });
    } else {
      tabIndicator.style.transform = `translateX(${x}px)`;
      tabIndicator.style.width = `${width}px`;
    }
  }

  // ---------- Theme Switching (Daylight <-> Blossom) ----------
  function applyTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    document.querySelector('meta[name="theme-color"]')?.setAttribute(
      'content',
      theme === 'blossom' ? '#5872a6' : '#fdfcfb'
    );
    document.querySelectorAll('.theme-btn').forEach(btn => {
      const active = btn.dataset.themePick === theme;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
    try { localStorage.setItem('qr_studio_theme', theme); } catch (_) { /* ignore */ }
    if (hasGsap() && !reduceMotion) {
      gsap.fromTo(
        '.glass-card',
        { y: 6, scale: 0.992 },
        { y: 0, scale: 1, duration: 0.4, stagger: 0.04, ease: 'power2.out', clearProps: 'transform' }
      );
    }
    const activeTab = document.querySelector('.tab-btn.active');
    requestAnimationFrame(() => animateTabIndicator(activeTab, true));
  }

  document.querySelectorAll('.theme-btn').forEach(btn => {
    btn.addEventListener('click', () => applyTheme(btn.dataset.themePick));
  });
  try {
    const saved = localStorage.getItem('qr_studio_theme');
    if (saved === 'blossom' || saved === 'daylight') applyTheme(saved);
  } catch (_) { /* ignore */ }

  // ---------- Progressive EyeDropper API ----------
  if (typeof window.EyeDropper === 'function') {
    document.querySelectorAll('[data-eyedrop]').forEach(btn => {
      btn.hidden = false;
      btn.addEventListener('click', async () => {
        try {
          const dropper = new window.EyeDropper();
          const result = await dropper.open();
          if (result?.sRGBHex) {
            clearPresetHighlight();
            setColor(btn.dataset.eyedrop, result.sRGBHex);
            schedulePreview(30);
          }
        } catch (_) { /* user cancelled */ }
      });
    });
  }

  // ---------- Helpers ----------
  function setVal(id, value) {
    const el = byId(id);
    if (el) el.value = String(value);
  }

  function hexToRgb(hex) {
    return [1, 3, 5].map(i => parseInt(hex.slice(i, i + 2), 16));
  }

  function rgbToHex(rgb) {
    return `#${rgb.map(v => Math.max(0, Math.min(255, v)).toString(16).padStart(2, '0')).join('')}`.toUpperCase();
  }

  function luminance(hex) {
    const ch = hexToRgb(hex).map(v => {
      const c = v / 255;
      return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
  }

  function contrastRatio(c1, c2) {
    const a = luminance(c1);
    const b = luminance(c2);
    return (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
  }

  function darkenUntilPass(fg, bg, minRatio = 4.6) {
    let [r, g, b] = hexToRgb(fg);
    const bgLight = luminance(bg) >= 0.4;
    for (let i = 0; i < 100; i += 1) {
      const candidate = rgbToHex([r, g, b]);
      if (contrastRatio(candidate, bg) >= minRatio) return candidate;
      if (bgLight) {
        r = Math.floor(r * 0.94);
        g = Math.floor(g * 0.94);
        b = Math.floor(b * 0.94);
      } else {
        r = Math.min(255, Math.ceil(r + (255 - r) * 0.1));
        g = Math.min(255, Math.ceil(g + (255 - g) * 0.1));
        b = Math.min(255, Math.ceil(b + (255 - b) * 0.1));
      }
    }
    return bgLight ? '#111111' : '#FFFFFF';
  }

  function updateGradientBar() {
    const bar = byId('gradient-preview-bar');
    if (!bar) return;
    const c1 = byId('foreground').value;
    const c2 = byId('gradient_color_2').value;
    const angle = byId('gradient_angle').value || '135';
    bar.style.background = `linear-gradient(${angle}deg, ${c1}, ${c2})`;
  }

  function updateContrastBanner() {
    const fg = byId('foreground').value;
    const bg = byId('background').value;
    const gradOn = byId('gradient_enabled').value === '1';
    const fg2 = byId('gradient_color_2').value;
    let ratio = contrastRatio(fg, bg);
    if (gradOn && safeHex(fg2)) ratio = Math.min(ratio, contrastRatio(fg2, bg));
    const banner = byId('contrast-banner');
    const label = byId('contrast-label');
    const desc = byId('contrast-desc');
    const fixBtn = byId('fix-contrast');
    const fill = byId('contrast-fill');
    const pass = ratio >= 4.5;
    banner.dataset.state = pass ? 'good' : 'warn';
    label.textContent = `Contrast ${ratio.toFixed(2)}:1 · ${pass ? 'Scan-ready' : 'Low contrast'}`;
    desc.textContent = pass
      ? 'Meets the recommended 4.5:1 ratio for reliable camera scanning.'
      : 'Light colours can fail on some cameras. Use Auto-fix to deepen slightly.';
    fixBtn.hidden = pass;
    if (fill) fill.style.width = `${Math.max(4, Math.min(100, (ratio / 21) * 100))}%`;
    updateGradientBar();
  }

  function setSwatchVisual(name, hex) {
    document.querySelectorAll(`[data-color="${name}"]`).forEach(el => {
      el.value = hex;
      const shell = el.closest('.swatch-shell');
      if (shell) shell.style.setProperty('--sw', hex);
    });
  }

  function setColorNoRecurse(name, hex) {
    setVal(name, hex);
    const hexInput = byId(`${name}-hex`);
    if (hexInput) hexInput.value = hex;
    setSwatchVisual(name, hex);
  }

  function setColor(name, rawHex) {
    if (!safeHex(rawHex)) return;
    const hex = rawHex.trim().toUpperCase();
    setVal(name, hex);
    const hexInput = byId(`${name}-hex`);
    if (hexInput) hexInput.value = hex;
    const rgbInput = byId(`${name}-rgb`);
    if (rgbInput) rgbInput.value = hexToRgb(hex).join(', ');
    setSwatchVisual(name, hex);
    if (byId('finder_color_mode').value === 'inherit') {
      if (name === 'foreground') {
        setColorNoRecurse('finder_outer_color', hex);
        setColorNoRecurse('finder_center_color', hex);
      } else if (name === 'background') {
        setColorNoRecurse('finder_ring_color', hex);
      }
    }
    updateContrastBanner();
  }

  function updateRoundnessUI() {
    const shape = byId('module_shape').value;
    const adjustable = shape === 'soft' || shape === 'rounded' || shape === 'rounded-rect';
    const range = byId('module-roundness-range');
    range.disabled = !adjustable;
    byId('roundness-output').value = `${range.value}%`;
    byId('roundness-help').textContent = adjustable
      ? 'Adjusts curve softness for Liquid, Rounded, and Classy patterns.'
      : 'Roundness applies to Liquid, Rounded, and Classy patterns.';
  }

  function updateCornerRadiusUI() {
    const shapes = [
      byId('finder_shape').value,
      byId('finder_inner_shape').value,
      byId('finder_center_shape').value,
    ];
    byId('corner-radius-block').hidden = !shapes.includes('custom');
    byId('finder-radius-output').value = `${byId('finder-radius-range').value}%`;
  }

  function syncFinderUI() {
    const outer = byId('finder_shape').value;
    const inner = byId('finder_inner_shape').value;
    const center = byId('finder_center_shape').value;
    document.querySelectorAll('.finder-shapes button').forEach(btn => {
      btn.setAttribute('aria-pressed', String(btn.dataset.value === outer));
    });
    document.querySelectorAll('[data-target="finder_inner_shape"] button').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.value === inner);
    });
    document.querySelectorAll('[data-target="finder_center_shape"] button').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.value === center);
    });
    updateCornerRadiusUI();
  }

  function setModuleShape(shape) {
    setVal('module_shape', shape);
    document.querySelectorAll('.module-shapes [data-control="module_shape"]').forEach(btn => {
      btn.setAttribute('aria-pressed', String(btn.dataset.value === shape));
    });
    updateRoundnessUI();
  }

  function setAlignmentStyle(style) {
    setVal('alignment_style', style);
    document.querySelectorAll('[data-align]').forEach(btn => {
      const active = btn.dataset.align === style;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
  }

  function setExportButtons(enabled) {
    canDownload = enabled;
    downloadBtn.disabled = !enabled;
    downloadSvgBtn.disabled = !enabled;
    copyPngBtn.disabled = !enabled;
    openLightboxBtn.disabled = previewImage.hidden;
  }

  function clearPresetHighlight() {
    document.querySelectorAll('.preset-chip').forEach(btn => {
      btn.classList.remove('active');
      btn.setAttribute('aria-pressed', 'false');
    });
  }

  function applyPreset(name) {
    const p = PRESETS[name];
    if (!p) return;
    setColor('foreground', p.foreground);
    setColor('background', p.background);
    setVal('gradient_enabled', p.gradient_enabled ? '1' : '0');
    byId('gradient-toggle').checked = Boolean(p.gradient_enabled);
    byId('gradient-fields').hidden = !p.gradient_enabled;
    setColor('gradient_color_2', p.gradient_color_2);
    setVal('finder_color_mode', 'inherit');
    byId('custom-finder-colors').checked = false;
    byId('finder-color-fields').hidden = true;
    setColorNoRecurse('finder_outer_color', p.foreground);
    setColorNoRecurse('finder_center_color', p.foreground);
    setColorNoRecurse('finder_ring_color', p.background);

    setModuleShape(p.module_shape);
    setVal('module_roundness', p.module_roundness);
    byId('module-roundness-range').value = String(p.module_roundness);
    updateRoundnessUI();
    setAlignmentStyle(p.alignment_style);

    setVal('finder_shape', p.finder_shape);
    setVal('finder_inner_shape', p.finder_inner_shape);
    setVal('finder_center_shape', p.finder_center_shape);
    const allSame = p.finder_shape === p.finder_inner_shape && p.finder_inner_shape === p.finder_center_shape;
    syncCorners = allSame;
    byId('sync-corners').checked = allSame;
    byId('corner-inner-block').hidden = allSame;
    byId('corner-center-block').hidden = allSame;
    byId('outer-shape-label').textContent = allSame ? 'Corner marker shape' : 'Outer frame shape';
    syncFinderUI();

    document.querySelectorAll('.preset-chip').forEach(btn => {
      const active = btn.dataset.preset === name;
      btn.classList.toggle('active', active);
      btn.setAttribute('aria-pressed', String(active));
    });
    updateContrastBanner();
    schedulePreview(20);
  }

  function schedulePreview(delay = 140) {
    clearTimeout(timer);
    if (!dataInput.value.trim()) {
      formError.hidden = true;
      dataInput.removeAttribute('aria-invalid');
      previewImage.hidden = true;
      emptyPreview.hidden = false;
      metaChips.hidden = true;
      statusCard.dataset.state = 'idle';
      statusTitle.textContent = 'Waiting for content';
      statusMessage.textContent = 'Enter a URL or text to run a local ZXing-C++ decode check.';
      downloadHint.hidden = true;
      setExportButtons(false);
      return;
    }
    timer = setTimeout(fetchPreview, delay);
  }

  async function fetchPreview() {
    if (!dataInput.value.trim()) return;
    if (controller) controller.abort();
    controller = new AbortController();
    const myId = ++reqId;

    loadingPill.hidden = false;

    try {
      const response = await fetch('/api/generate', {
        method: 'POST',
        body: new FormData(form),
        signal: controller.signal,
      });
      const result = await response.json();
      if (myId !== reqId) return;

      if (!response.ok) {
        formError.textContent = result.error || 'Check the entered content.';
        formError.hidden = false;
        dataInput.setAttribute('aria-invalid', 'true');
        statusCard.dataset.state = 'attention';
        statusTitle.textContent = 'Needs attention';
        statusMessage.textContent = result.error || 'Fix the input to generate a preview.';
        metaChips.hidden = true;
        setExportButtons(false);
        return;
      }

      formError.hidden = true;
      dataInput.removeAttribute('aria-invalid');
      const wasHidden = previewImage.hidden;
      previewImage.src = result.image;
      previewImage.hidden = false;
      emptyPreview.hidden = true;
      downloadSize.textContent = `${result.settings.resolution} px`;

      if (hasGsap() && !reduceMotion) {
        gsap.fromTo(
          previewImage,
          { scale: wasHidden ? 0.92 : 0.975, opacity: wasHidden ? 0 : 0.65 },
          { scale: 1, opacity: 1, duration: wasHidden ? 0.45 : 0.28, ease: 'power2.out', clearProps: 'transform' }
        );
      }

      const passed = result.status.startsWith('Passed');
      statusCard.dataset.state = passed ? 'passed' : 'attention';
      statusTitle.textContent = passed ? 'Scan check passed' : result.status;
      statusMessage.textContent = result.scan_message || 'Decoded accurately with local ZXing-C++.';

      if (result.meta) {
        metaContrast.textContent = `${result.meta.contrast_ratio}:1`;
        metaVersion.textContent = `v${result.meta.version} · ${result.meta.modules}×${result.meta.modules}`;
        metaChips.hidden = false;
      }

      setExportButtons(result.can_download === true);
      downloadHint.hidden = result.can_download === true;
      if (!result.can_download) {
        downloadHint.textContent = 'Adjust contrast or pattern until local scan check passes.';
      }
    } catch (err) {
      if (err.name === 'AbortError' || myId !== reqId) return;
      statusCard.dataset.state = 'attention';
      statusTitle.textContent = 'Renderer unreachable';
      statusMessage.textContent = 'Could not reach the local server. Make sure app.py is running.';
      setExportButtons(false);
    } finally {
      if (myId === reqId) loadingPill.hidden = true;
    }
  }

  // ---------- Tab switching with GSAP sliding pill ----------
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.addEventListener('click', () => {
      const tab = btn.dataset.tab;
      document.querySelectorAll('.tab-btn').forEach(b => {
        const active = b === btn;
        b.classList.toggle('active', active);
        b.setAttribute('aria-selected', String(active));
      });
      animateTabIndicator(btn);
      document.querySelectorAll('.tab-panel').forEach(panel => {
        const show = panel.id === `tab-${tab}`;
        panel.hidden = !show;
        if (show && hasGsap() && !reduceMotion) {
          gsap.fromTo(panel, { y: 8, autoAlpha: 0 }, { y: 0, autoAlpha: 1, duration: 0.28, ease: 'power2.out', clearProps: 'transform' });
        }
      });
    });
  });

  window.addEventListener('resize', () => {
    animateTabIndicator(document.querySelector('.tab-btn.active'), true);
  });

  // ---------- Preview Surface Switcher ----------
  function setSurface(surface) {
    previewStage.classList.remove('surface-light', 'surface-dark', 'surface-checker');
    previewStage.classList.add(`surface-${surface}`);
    document.querySelectorAll('.surface-btn').forEach(btn => {
      btn.classList.toggle('active', btn.dataset.surface === surface);
    });
  }
  document.querySelectorAll('.surface-btn').forEach(btn => {
    btn.addEventListener('click', () => setSurface(btn.dataset.surface));
  });

  // ---------- Lightbox ----------
  const lightbox = byId('lightbox');
  const lightboxImg = byId('lightbox-image');
  const lightboxCard = byId('lightbox-card');

  function openLightbox() {
    if (previewImage.hidden) return;
    lightboxImg.src = previewImage.src;
    lightbox.hidden = false;
    if (hasGsap() && !reduceMotion) {
      gsap.fromTo('#lightbox-close-bg', { autoAlpha: 0 }, { autoAlpha: 1, duration: 0.22 });
      gsap.fromTo(lightboxCard, { scale: 0.94, y: 12, autoAlpha: 0 }, { scale: 1, y: 0, autoAlpha: 1, duration: 0.3, ease: 'power3.out' });
    }
  }
  function closeLightbox() {
    if (lightbox.hidden) return;
    if (hasGsap() && !reduceMotion) {
      gsap.to(lightboxCard, { scale: 0.96, y: 8, autoAlpha: 0, duration: 0.18, onComplete: () => { lightbox.hidden = true; } });
    } else {
      lightbox.hidden = true;
    }
  }
  openLightboxBtn.addEventListener('click', openLightbox);
  byId('lightbox-close').addEventListener('click', closeLightbox);
  byId('lightbox-close-bg').addEventListener('click', closeLightbox);
  window.addEventListener('keydown', e => {
    if (e.key === 'Escape') closeLightbox();
  });

  // ---------- URL / Text Mode ----------
  document.querySelectorAll('[data-mode]').forEach(btn => {
    btn.addEventListener('click', () => {
      const mode = btn.dataset.mode;
      setVal('input_mode', mode);
      document.querySelectorAll('[data-mode]').forEach(b => {
        const active = b === btn;
        b.classList.toggle('active', active);
        b.setAttribute('aria-pressed', String(active));
      });
      byId('data-label').textContent = mode === 'url' ? 'Destination URL' : 'Text content';
      dataInput.placeholder = mode === 'url' ? 'https://example.com' : 'Type any text, Wi-Fi note, or ID';
      dataInput.inputMode = mode === 'url' ? 'url' : 'text';
      schedulePreview(80);
    });
  });

  dataInput.addEventListener('input', () => {
    clearDataBtn.hidden = !dataInput.value;
    schedulePreview(160);
  });
  clearDataBtn.addEventListener('click', () => {
    dataInput.value = '';
    clearDataBtn.hidden = true;
    dataInput.focus();
    schedulePreview(0);
  });
  byId('try-demo').addEventListener('click', () => {
    setVal('input_mode', 'url');
    document.querySelectorAll('[data-mode]').forEach(b => {
      const active = b.dataset.mode === 'url';
      b.classList.toggle('active', active);
      b.setAttribute('aria-pressed', String(active));
    });
    byId('data-label').textContent = 'Destination URL';
    dataInput.value = DEMO_URL;
    clearDataBtn.hidden = false;
    schedulePreview(0);
  });
  byId('reset-defaults').addEventListener('click', () => {
    clearLogo();
    setVal('transparent', '0');
    byId('transparent-toggle').checked = false;
    setSurface('light');
    setVal('margin', '4');
    byId('margin-range').value = '4';
    byId('margin-output').value = '4 modules';
    setVal('resolution', '1200');
    document.querySelectorAll('[data-res]').forEach(b => b.classList.toggle('active', b.dataset.res === '1200'));
    setVal('error_level', 'H');
    document.querySelectorAll('[data-ec]').forEach(b => b.classList.toggle('active', b.dataset.ec === 'H'));
    applyPreset('Studio Rose');
  });

  // ---------- Presets & Style ----------
  document.querySelectorAll('.preset-chip').forEach(btn => {
    btn.addEventListener('click', () => applyPreset(btn.dataset.preset));
  });
  document.querySelectorAll('.module-shapes [data-control="module_shape"]').forEach(btn => {
    btn.addEventListener('click', () => {
      clearPresetHighlight();
      setModuleShape(btn.dataset.value);
      schedulePreview(40);
    });
  });
  byId('module-roundness-range').addEventListener('input', e => {
    clearPresetHighlight();
    setVal('module_roundness', e.target.value);
    updateRoundnessUI();
    schedulePreview(120);
  });
  document.querySelectorAll('[data-align]').forEach(btn => {
    btn.addEventListener('click', () => {
      clearPresetHighlight();
      setAlignmentStyle(btn.dataset.align);
      schedulePreview(40);
    });
  });

  // ---------- Corners ----------
  byId('sync-corners').addEventListener('change', e => {
    syncCorners = e.target.checked;
    byId('corner-inner-block').hidden = syncCorners;
    byId('corner-center-block').hidden = syncCorners;
    byId('outer-shape-label').textContent = syncCorners ? 'Corner marker shape' : 'Outer frame shape';
    if (syncCorners) {
      const outer = byId('finder_shape').value;
      setVal('finder_inner_shape', outer);
      setVal('finder_center_shape', outer);
      syncFinderUI();
      schedulePreview(40);
    }
  });
  document.querySelectorAll('.finder-shapes button').forEach(btn => {
    btn.addEventListener('click', () => {
      clearPresetHighlight();
      const shape = btn.dataset.value;
      setVal('finder_shape', shape);
      if (syncCorners) {
        setVal('finder_inner_shape', shape);
        setVal('finder_center_shape', shape);
      }
      syncFinderUI();
      schedulePreview(40);
    });
  });
  ['finder_inner_shape', 'finder_center_shape'].forEach(target => {
    document.querySelectorAll(`[data-target="${target}"] button`).forEach(btn => {
      btn.addEventListener('click', () => {
        clearPresetHighlight();
        setVal(target, btn.dataset.value);
        syncFinderUI();
        schedulePreview(40);
      });
    });
  });
  byId('finder-radius-range').addEventListener('input', e => {
    setVal('finder_radius', e.target.value);
    byId('finder-radius-output').value = `${e.target.value}%`;
    schedulePreview(120);
  });
  byId('custom-finder-colors').addEventListener('change', e => {
    const on = e.target.checked;
    setVal('finder_color_mode', on ? 'custom' : 'inherit');
    byId('finder-color-fields').hidden = !on;
    if (!on) {
      setColorNoRecurse('finder_outer_color', byId('foreground').value);
      setColorNoRecurse('finder_center_color', byId('foreground').value);
      setColorNoRecurse('finder_ring_color', byId('background').value);
    }
    schedulePreview(40);
  });

  // ---------- Colors & Swap ----------
  function bindColor(name) {
    document.querySelectorAll(`[data-color="${name}"]`).forEach(picker => {
      picker.addEventListener('input', e => {
        clearPresetHighlight();
        setColor(name, e.target.value);
        schedulePreview(90);
      });
    });
    const hexEl = byId(`${name}-hex`);
    if (hexEl) {
      hexEl.addEventListener('input', e => {
        if (safeHex(e.target.value)) {
          clearPresetHighlight();
          setColor(name, e.target.value);
          schedulePreview(120);
        }
      });
    }
    const rgbEl = byId(`${name}-rgb`);
    if (rgbEl) {
      rgbEl.addEventListener('input', e => {
        const vals = e.target.value.trim().split(/[\s,]+/).map(Number);
        if (vals.length === 3 && vals.every(v => Number.isInteger(v) && v >= 0 && v <= 255)) {
          clearPresetHighlight();
          setColor(name, rgbToHex(vals));
          schedulePreview(120);
        }
      });
    }
  }
  ['foreground', 'background', 'gradient_color_2', 'finder_outer_color', 'finder_ring_color', 'finder_center_color'].forEach(bindColor);

  byId('swap-colors').addEventListener('click', () => {
    const fg = byId('foreground').value;
    const bg = byId('background').value;
    clearPresetHighlight();
    setColor('foreground', bg);
    setColor('background', fg);
    schedulePreview(40);
  });

  document.querySelectorAll('[data-swatch]').forEach(btn => {
    btn.addEventListener('click', () => {
      clearPresetHighlight();
      setColor('foreground', btn.dataset.swatch);
      schedulePreview(40);
    });
  });

  byId('fix-contrast').addEventListener('click', () => {
    const bg = byId('background').value;
    setColor('foreground', darkenUntilPass(byId('foreground').value, bg));
    if (byId('gradient_enabled').value === '1') {
      setColor('gradient_color_2', darkenUntilPass(byId('gradient_color_2').value, bg));
    }
    schedulePreview(40);
  });

  byId('transparent-toggle').addEventListener('change', e => {
    const on = e.target.checked;
    setVal('transparent', on ? '1' : '0');
    setSurface(on ? 'checker' : 'light');
    schedulePreview(40);
  });

  // ---------- Gradient ----------
  byId('gradient-toggle').addEventListener('change', e => {
    clearPresetHighlight();
    const on = e.target.checked;
    setVal('gradient_enabled', on ? '1' : '0');
    byId('gradient-fields').hidden = !on;
    updateContrastBanner();
    schedulePreview(40);
  });
  byId('gradient-angle-range').addEventListener('input', e => {
    setVal('gradient_angle', e.target.value);
    byId('gradient-angle-output').value = `${e.target.value}°`;
    updateGradientBar();
    schedulePreview(120);
  });
  document.querySelectorAll('[data-angle]').forEach(btn => {
    btn.addEventListener('click', () => {
      const a = btn.dataset.angle;
      setVal('gradient_angle', a);
      byId('gradient-angle-range').value = a;
      byId('gradient-angle-output').value = `${a}°`;
      updateGradientBar();
      schedulePreview(40);
    });
  });

  // ---------- Logo ----------
  const logoInput = byId('logo');
  const logoDropzone = byId('logo-dropzone');
  const logoToggle = byId('logo-enabled-toggle');

  function updateEcLock() {
    const logoActive = byId('logo_enabled').value === '1' && logoInput.files.length > 0;
    byId('ec-auto-note').hidden = !logoActive;
    document.querySelectorAll('[data-ec]').forEach(btn => {
      btn.disabled = logoActive;
      if (logoActive) btn.classList.toggle('active', btn.dataset.ec === 'H');
      else btn.classList.toggle('active', btn.dataset.ec === byId('error_level').value);
    });
  }

  function clearLogo() {
    logoInput.value = '';
    setVal('logo_enabled', '0');
    logoToggle.checked = false;
    byId('logo-empty-state').hidden = false;
    byId('logo-selected-state').hidden = true;
    if (lastBlobUrl) {
      URL.revokeObjectURL(lastBlobUrl);
      lastBlobUrl = null;
    }
    updateEcLock();
  }

  function handleLogoSelected() {
    const file = logoInput.files[0];
    if (!file) {
      clearLogo();
      schedulePreview(40);
      return;
    }
    if (lastBlobUrl) URL.revokeObjectURL(lastBlobUrl);
    lastBlobUrl = URL.createObjectURL(file);
    byId('logo-thumb').src = lastBlobUrl;
    byId('logo-filename').textContent = file.name;
    byId('logo-empty-state').hidden = true;
    byId('logo-selected-state').hidden = false;
    setVal('logo_enabled', '1');
    logoToggle.checked = true;
    updateEcLock();
    schedulePreview(40);
  }

  logoInput.addEventListener('change', handleLogoSelected);
  ['dragenter', 'dragover'].forEach(evt => {
    logoDropzone.addEventListener(evt, () => logoDropzone.classList.add('dragover'));
  });
  ['dragleave', 'drop'].forEach(evt => {
    logoDropzone.addEventListener(evt, () => logoDropzone.classList.remove('dragover'));
  });
  byId('remove-logo').addEventListener('click', e => {
    e.preventDefault();
    e.stopPropagation();
    clearLogo();
    schedulePreview(40);
  });
  logoToggle.addEventListener('change', e => {
    setVal('logo_enabled', e.target.checked ? '1' : '0');
    updateEcLock();
    schedulePreview(40);
  });
  byId('logo-size-range').addEventListener('input', e => {
    setVal('logo_size', e.target.value);
    byId('logo-size-output').value = `${e.target.value}%`;
    schedulePreview(120);
  });
  document.querySelectorAll('[data-plate]').forEach(btn => {
    btn.addEventListener('click', () => {
      const val = btn.dataset.plate;
      setVal('logo_plate_shape', val);
      setVal('logo_plate', val === 'none' ? '0' : '1');
      document.querySelectorAll('[data-plate]').forEach(b => b.classList.toggle('active', b === btn));
      schedulePreview(40);
    });
  });

  // ---------- Export ----------
  document.querySelectorAll('[data-res]').forEach(btn => {
    btn.addEventListener('click', () => {
      const r = btn.dataset.res;
      setVal('resolution', r);
      downloadSize.textContent = `${r} px`;
      document.querySelectorAll('[data-res]').forEach(b => b.classList.toggle('active', b === btn));
      schedulePreview(40);
    });
  });
  byId('margin-range').addEventListener('input', e => {
    setVal('margin', e.target.value);
    byId('margin-output').value = `${e.target.value} modules`;
    schedulePreview(120);
  });
  document.querySelectorAll('[data-ec]').forEach(btn => {
    btn.addEventListener('click', () => {
      setVal('error_level', btn.dataset.ec);
      document.querySelectorAll('[data-ec]').forEach(b => b.classList.toggle('active', b === btn));
      schedulePreview(40);
    });
  });

  form.addEventListener('submit', e => {
    e.preventDefault();
    fetchPreview();
  });

  async function downloadFile(mode, filename) {
    if (!canDownload) return;
    const body = new FormData(form);
    body.set('download', mode);
    try {
      const response = await fetch('/api/generate', { method: 'POST', body });
      if (!response.ok) {
        const res = await response.json();
        downloadHint.textContent = res.error || 'Export failed.';
        downloadHint.hidden = false;
        return;
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (_err) {
      downloadHint.textContent = 'Export failed. Make sure the local server is running.';
      downloadHint.hidden = false;
    }
  }

  downloadBtn.addEventListener('click', () => downloadFile('1', 'qr-code.png'));
  downloadSvgBtn.addEventListener('click', () => downloadFile('svg', 'qr-code.svg'));
  copyPngBtn.addEventListener('click', async () => {
    if (!canDownload || !navigator.clipboard || !window.ClipboardItem) return;
    const body = new FormData(form);
    body.set('download', '1');
    const orig = copyPngBtn.textContent;
    try {
      const res = await fetch('/api/generate', { method: 'POST', body });
      if (!res.ok) return;
      const blob = await res.blob();
      await navigator.clipboard.write([new ClipboardItem({ 'image/png': blob })]);
      copyPngBtn.textContent = 'Copied!';
      setTimeout(() => { copyPngBtn.textContent = orig; }, 1400);
    } catch (_err) {
      copyPngBtn.textContent = 'Copy unavailable';
      setTimeout(() => { copyPngBtn.textContent = orig; }, 1600);
    }
  });

  // Initial sync
  updateRoundnessUI();
  syncFinderUI();
  updateContrastBanner();
  updateEcLock();
  requestAnimationFrame(() => animateTabIndicator(document.querySelector('.tab-btn.active'), true));
})();
