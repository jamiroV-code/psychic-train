/* Original source-authored vector for the local justowling study. No external assets. */

const FULL_OWL = `
  <svg class="jo-owl__svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240" role="img" aria-label="Original owl perched on a branch inside an open circle">
    <g class="jo-owl__frame" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round">
      <path class="jo-owl__circle" d="M 72 210 A 103 103 0 1 1 193 193" />
      <path class="jo-owl__branch" d="M 42 190 C 76 183 102 188 127 187 C 155 186 179 180 202 176 M 174 182 L 186 168 M 72 186 L 61 178" />
      <path class="jo-owl__twig" d="M 186 168 L 194 167 M 61 178 L 60 172" />
    </g>
    <g class="jo-owl__bird" fill="currentColor">
      <!-- A narrow, folded mantle and offset tail keep this a perched bird, not a round mascot. -->
      <path d="M 91 103 C 83 119 82 141 90 158 C 95 170 105 178 117 181 L 115 207 L 126 201 L 134 206 L 134 179 C 151 172 161 156 162 138 C 164 124 157 109 151 104 Z" />
      <path class="jo-owl__cut" d="M 97 119 C 91 137 98 160 114 170 C 101 155 99 137 103 123 Z M 148 119 C 154 135 150 154 137 168 C 146 150 146 135 142 124 Z" />
      <g class="jo-owl__engraving" fill="none" stroke-linecap="round">
        <path d="M 113 132 L 118 138 L 123 132 M 124 146 L 129 152 L 134 146 M 109 154 L 114 160 L 119 154" />
        <path d="M 121 188 L 121 198 M 128 187 L 128 196" />
      </g>
      <g class="jo-owl__head">
        <!-- Low swept ear tufts, a wide brow, and a tapered cheek form one asymmetric silhouette. -->
        <path d="M 77 54 L 97 62 C 109 55 132 54 148 61 L 165 51 L 161 75 C 168 88 163 104 152 113 C 144 120 132 123 122 125 C 109 121 96 119 86 110 C 74 100 72 86 79 75 Z" />
        <path class="jo-owl__cut" d="M 84 70 C 95 67 110 71 120 82 C 110 75 94 76 84 83 Z M 125 81 C 136 69 149 66 157 66 L 155 79 C 144 74 135 76 125 81 Z" />
        <g class="jo-owl__eyes">
          <path class="jo-owl__cut" d="M 84 87 C 90 79 105 77 116 86 C 113 99 103 105 95 101 C 89 99 85 94 84 87 Z M 127 86 C 137 77 150 78 157 85 C 157 94 151 101 144 102 C 136 103 129 97 127 86 Z" />
          <ellipse cx="103" cy="89" rx="5.3" ry="7.4" />
          <ellipse cx="140" cy="88.5" rx="5.3" ry="7.4" />
          <path class="jo-owl__cut" d="M 100.5 85.5 L 102 84 L 103 86 L 101.5 87.5 Z M 137.5 85 L 139 83.5 L 140 85.5 L 138.5 87 Z" />
        </g>
        <path class="jo-owl__cut" d="M 117 95 L 127 95 L 122 108 Z" />
        <g class="jo-owl__engraving" fill="none" stroke-linecap="round">
          <path d="M 89 106 L 98 111 M 105 112 L 114 116 M 133 115 L 141 111 M 149 107 L 154 103" />
        </g>
      </g>
      <g class="jo-owl__feet" fill="none" stroke="currentColor" stroke-linecap="round">
        <path d="M 102 179 L 101 187 M 108 180 L 108 188 M 138 178 L 139 186 M 144 176 L 146 184" />
      </g>
    </g>
  </svg>`;

const COMPACT_OWL = `
  <svg class="jo-owl__svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240" role="img" aria-label="Original justowling owl mark">
    <path fill="currentColor" d="M 28 38 L 73 57 C 102 42 142 43 169 55 L 212 33 L 202 94 C 218 135 200 177 166 195 L 121 219 L 76 197 C 39 179 21 139 37 98 Z" />
    <path class="jo-owl__cut" d="M 45 112 C 62 86 95 85 113 108 C 111 139 94 156 74 149 C 58 144 49 132 45 112 Z M 130 107 C 151 84 184 85 196 108 C 192 133 179 149 161 150 C 142 150 132 131 130 107 Z M 111 151 L 132 151 L 122 178 Z" />
    <ellipse fill="currentColor" cx="83" cy="118" rx="12" ry="19" />
    <ellipse fill="currentColor" cx="159" cy="117" rx="12" ry="19" />
  </svg>`;

const STYLES = `
  .jo-owl {
    display: block;
    width: 100%;
    color: var(--ink, #282923);
    line-height: 0;
  }
  .jo-owl > .jo-owl__svg { display: block; width: 100%; height: auto; overflow: visible; }
  .jo-owl .jo-owl__cut { fill: var(--paper, #ddc0a2); }
  .jo-owl .jo-owl__circle { stroke-width: 1.25; }
  .jo-owl .jo-owl__branch { stroke-width: 2.8; }
  .jo-owl .jo-owl__twig { stroke-width: 1.5; }
  .jo-owl .jo-owl__engraving { stroke: var(--paper, #ddc0a2); stroke-width: 1.45; }
  .jo-owl .jo-owl__feet { stroke-width: 3.2; }
  .jo-owl .jo-owl__head { transform-box: view-box; transform-origin: 120px 88px; transform: rotate(0deg); }
  .jo-owl .jo-owl__eyes { transform-box: view-box; transform-origin: 120px 89px; transform: scaleY(1); }
  .jo-owl.jo-owl--compact { width: 24px; height: 24px; flex: 0 0 24px; }
`;

/**
 * Mount a static-by-default owl. onState receives { running, playCount,
 * activeAnimationCount, reason }, where reason is "start", "end", or "stop".
 * playCount counts accepted motion runs; compact/reduced/hidden plays are no-ops.
 */
export function mountOwl(target, { compact = false, onState = () => {} } = {}) {
  const doc = target.ownerDocument;
  const win = doc.defaultView;
  const wrapper = doc.createElement('span');
  wrapper.className = compact ? 'jo-owl jo-owl--compact' : 'jo-owl';
  wrapper.innerHTML = `<style>${STYLES}</style>${compact ? COMPACT_OWL : FULL_OWL}`;
  target.appendChild(wrapper);

  const head = wrapper.querySelector('.jo-owl__head');
  const eyes = wrapper.querySelector('.jo-owl__eyes');
  const animations = new Set();
  const reducedMotion = win.matchMedia('(prefers-reduced-motion: reduce)');
  let running = false;
  let playCount = 0;
  let generation = 0;
  let destroyed = false;
  let intersectionObserver = null;
  let mutationObserver = null;

  function getState() {
    return { running, playCount, activeAnimationCount: animations.size };
  }

  function notify(reason) {
    onState({ ...getState(), reason });
  }

  function stop() {
    const wasRunning = running;
    generation += 1;
    running = false;
    for (const animation of animations) animation.cancel();
    animations.clear();
    // Cancel removes all animated effects: the authored SVG/CSS is the exact rest pose.
    if (wasRunning) notify('stop');
    return getState();
  }

  function isVisible() {
    if (doc.hidden || !wrapper.isConnected) return false;
    for (let element = wrapper; element; element = element.parentElement) {
      if (element.hidden) return false;
      const style = win.getComputedStyle(element);
      if (style.display === 'none' || style.visibility !== 'visible' || Number(style.opacity) === 0) return false;
    }
    const rect = wrapper.getBoundingClientRect();
    return rect.width > 0 && rect.height > 0 && rect.bottom > 0 && rect.right > 0
      && rect.top < win.innerHeight && rect.left < win.innerWidth;
  }

  function cancelWhenUnavailable() {
    if (running && (reducedMotion.matches || !isVisible())) stop();
  }

  function play() {
    if (destroyed) return getState();
    stop();
    if (compact || reducedMotion.matches || !isVisible() || typeof head.animate !== 'function') return getState();

    const currentGeneration = generation;
    const timing = { duration: 2400, fill: 'none' };
    const headMotion = head.animate([
      { transform: 'rotate(0deg)', offset: 0 },
      { transform: 'rotate(0deg)', offset: 0.16, easing: 'cubic-bezier(.36,0,.24,1)' },
      { transform: 'rotate(-4.5deg)', offset: 0.4 },
      { transform: 'rotate(-4.5deg)', offset: 0.58, easing: 'cubic-bezier(.4,0,.2,1)' },
      { transform: 'rotate(1.8deg)', offset: 0.8, easing: 'cubic-bezier(.4,0,.2,1)' },
      { transform: 'rotate(0deg)', offset: 1 },
    ], timing);
    const eyeMotion = eyes.animate([
      { transform: 'scaleY(1)', offset: 0 },
      { transform: 'scaleY(1)', offset: 0.105 },
      { transform: 'scaleY(.055)', offset: 0.14 },
      { transform: 'scaleY(1)', offset: 0.185 },
      { transform: 'scaleY(1)', offset: 0.71 },
      { transform: 'scaleY(.055)', offset: 0.745 },
      { transform: 'scaleY(1)', offset: 0.79 },
      { transform: 'scaleY(1)', offset: 1 },
    ], timing);
    animations.add(headMotion);
    animations.add(eyeMotion);
    running = true;
    playCount += 1;

    // Attach rejection handling before notifying the host, which may synchronously stop/destroy.
    Promise.all([headMotion.finished, eyeMotion.finished]).then(() => {
      if (destroyed || currentGeneration !== generation) return;
      running = false;
      for (const animation of animations) animation.cancel();
      animations.clear();
      notify('end');
    }, () => {
      // A cancelled generation cannot finish or change the newer run's state.
    });
    notify('start');
    return getState();
  }

  if (!compact) {
    doc.addEventListener('visibilitychange', cancelWhenUnavailable);
    reducedMotion.addEventListener('change', cancelWhenUnavailable);
    win.addEventListener('pagehide', stop);
    // Geometry is sampled only on events, never by a timer or an animation-frame loop.
    win.addEventListener('scroll', cancelWhenUnavailable, true);
    win.addEventListener('resize', cancelWhenUnavailable);
    intersectionObserver = new win.IntersectionObserver((entries) => {
      if (running && entries.some((entry) => !entry.isIntersecting)) stop();
      else cancelWhenUnavailable();
    });
    intersectionObserver.observe(wrapper);
    mutationObserver = new win.MutationObserver(cancelWhenUnavailable);
    for (let element = wrapper; element; element = element.parentElement) {
      mutationObserver.observe(element, { attributes: true, attributeFilter: ['hidden', 'style', 'class'] });
    }
  }

  function destroy() {
    if (destroyed) return;
    destroyed = true;
    stop();
    intersectionObserver?.disconnect();
    mutationObserver?.disconnect();
    doc.removeEventListener('visibilitychange', cancelWhenUnavailable);
    reducedMotion.removeEventListener('change', cancelWhenUnavailable);
    win.removeEventListener('pagehide', stop);
    win.removeEventListener('scroll', cancelWhenUnavailable, true);
    win.removeEventListener('resize', cancelWhenUnavailable);
    wrapper.remove();
  }

  return { play, stop, destroy, getState };
}
