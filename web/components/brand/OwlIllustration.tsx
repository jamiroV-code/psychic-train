"use client";

import { useEffect, useRef, useState } from "react";

/** Original perched owl. Motion is opt-in, finite, and never changes the rest pose. */
export function OwlIllustration() {
  const svgRef = useRef<SVGSVGElement>(null);
  const headRef = useRef<SVGGElement>(null);
  const eyesRef = useRef<SVGGElement>(null);
  const playRef = useRef<(() => void) | null>(null);
  const stopRef = useRef<(() => void) | null>(null);
  const [running, setRunning] = useState(false);
  const [reduced, setReduced] = useState(false);
  const [supported, setSupported] = useState(false);

  useEffect(() => {
    const svg = svgRef.current;
    const head = headRef.current;
    const eyes = eyesRef.current;
    if (!svg || !head || !eyes) return;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
    const animations = new Set<Animation>();
    let generation = 0;
    let destroyed = false;
    let playing = false;
    setReduced(reducedMotion.matches);
    setSupported(typeof head.animate === "function" && typeof eyes.animate === "function");

    function stop() {
      generation += 1;
      playing = false;
      for (const animation of animations) animation.cancel();
      animations.clear();
      // Cancelling removes every effect, leaving the exact authored SVG pose.
      if (!destroyed) setRunning(false);
    }

    function isVisible() {
      if (document.hidden || !svg!.isConnected) return false;
      for (let element: Element | null = svg; element; element = element.parentElement) {
        const style = window.getComputedStyle(element);
        if (element.hasAttribute("hidden") || style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0) return false;
      }
      const rect = svg!.getBoundingClientRect();
      return rect.width > 0 && rect.height > 0 && rect.bottom > 0 && rect.right > 0
        && rect.top < window.innerHeight && rect.left < window.innerWidth;
    }

    function cancelWhenUnavailable() {
      if (playing && (reducedMotion.matches || !isVisible())) stop();
    }

    function motionPreferenceChanged() {
      setReduced(reducedMotion.matches);
      cancelWhenUnavailable();
    }

    function play() {
      stop();
      if (destroyed || reducedMotion.matches || !isVisible() || typeof head!.animate !== "function" || typeof eyes!.animate !== "function") return;
      const currentGeneration = generation;
      const timing: KeyframeAnimationOptions = { duration: 2400, iterations: 1, fill: "none" };
      const headMotion = head!.animate([
        { transform: "rotate(0deg)", offset: 0 },
        { transform: "rotate(0deg)", offset: 0.16, easing: "cubic-bezier(.36,0,.24,1)" },
        { transform: "rotate(-4.5deg)", offset: 0.4 },
        { transform: "rotate(-4.5deg)", offset: 0.58, easing: "cubic-bezier(.4,0,.2,1)" },
        { transform: "rotate(1.8deg)", offset: 0.8, easing: "cubic-bezier(.4,0,.2,1)" },
        { transform: "rotate(0deg)", offset: 1 },
      ], timing);
      const eyeMotion = eyes!.animate([
        { transform: "scaleY(1)", offset: 0 },
        { transform: "scaleY(1)", offset: 0.105 },
        { transform: "scaleY(.055)", offset: 0.14 },
        { transform: "scaleY(1)", offset: 0.185 },
        { transform: "scaleY(1)", offset: 0.71 },
        { transform: "scaleY(.055)", offset: 0.745 },
        { transform: "scaleY(1)", offset: 0.79 },
        { transform: "scaleY(1)", offset: 1 },
      ], timing);
      animations.add(headMotion);
      animations.add(eyeMotion);
      playing = true;
      setRunning(true);
      Promise.all([headMotion.finished, eyeMotion.finished]).then(() => {
        if (!destroyed && generation === currentGeneration) stop();
      }, () => {
        // Cancellation belongs to its generation, never to a newer replay.
      });
    }

    playRef.current = play;
    stopRef.current = stop;
    document.addEventListener("visibilitychange", cancelWhenUnavailable);
    reducedMotion.addEventListener("change", motionPreferenceChanged);
    window.addEventListener("pagehide", stop);
    window.addEventListener("scroll", cancelWhenUnavailable, true);
    window.addEventListener("resize", cancelWhenUnavailable);
    const intersection = typeof IntersectionObserver === "undefined" ? null : new IntersectionObserver((entries) => {
      if (playing && entries.some((entry) => !entry.isIntersecting)) stop();
      else cancelWhenUnavailable();
    });
    intersection?.observe(svg);
    const mutation = new MutationObserver(cancelWhenUnavailable);
    for (let element: Element | null = svg; element; element = element.parentElement) {
      mutation.observe(element, { attributes: true, attributeFilter: ["hidden", "style", "class"] });
    }

    return () => {
      destroyed = true;
      stop();
      playRef.current = null;
      stopRef.current = null;
      intersection?.disconnect();
      mutation.disconnect();
      document.removeEventListener("visibilitychange", cancelWhenUnavailable);
      reducedMotion.removeEventListener("change", motionPreferenceChanged);
      window.removeEventListener("pagehide", stop);
      window.removeEventListener("scroll", cancelWhenUnavailable, true);
      window.removeEventListener("resize", cancelWhenUnavailable);
    };
  }, []);

  return (
    <figure className="home-owl">
      <svg ref={svgRef} className="home-owl__art" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 240" role="img" aria-label="Original owl perched on a branch inside an open circle" focusable="false">
        <g fill="none" stroke="currentColor" strokeLinecap="round" strokeLinejoin="round">
          <path strokeWidth="1.25" d="M 72 210 A 103 103 0 1 1 193 193" />
          <path strokeWidth="2.8" d="M 42 190 C 76 183 102 188 127 187 C 155 186 179 180 202 176 M 174 182 L 186 168 M 72 186 L 61 178" />
          <path strokeWidth="1.5" d="M 186 168 L 194 167 M 61 178 L 60 172" />
        </g>
        <g fill="currentColor">
          <path d="M 91 103 C 83 119 82 141 90 158 C 95 170 105 178 117 181 L 115 207 L 126 201 L 134 206 L 134 179 C 151 172 161 156 162 138 C 164 124 157 109 151 104 Z" />
          <path fill="var(--owl-cut)" d="M 97 119 C 91 137 98 160 114 170 C 101 155 99 137 103 123 Z M 148 119 C 154 135 150 154 137 168 C 146 150 146 135 142 124 Z" />
          <g fill="none" stroke="var(--owl-cut)" strokeWidth="1.45" strokeLinecap="round">
            <path d="M 113 132 L 118 138 L 123 132 M 124 146 L 129 152 L 134 146 M 109 154 L 114 160 L 119 154" />
            <path d="M 121 188 L 121 198 M 128 187 L 128 196" />
          </g>
          <g ref={headRef} style={{ transformBox: "view-box", transformOrigin: "120px 88px", transform: "rotate(0deg)" }}>
            <path d="M 77 54 L 97 62 C 109 55 132 54 148 61 L 165 51 L 161 75 C 168 88 163 104 152 113 C 144 120 132 123 122 125 C 109 121 96 119 86 110 C 74 100 72 86 79 75 Z" />
            <path fill="var(--owl-cut)" d="M 84 70 C 95 67 110 71 120 82 C 110 75 94 76 84 83 Z M 125 81 C 136 69 149 66 157 66 L 155 79 C 144 74 135 76 125 81 Z" />
            <g ref={eyesRef} style={{ transformBox: "view-box", transformOrigin: "120px 89px", transform: "scaleY(1)" }}>
              <path fill="var(--owl-cut)" d="M 84 87 C 90 79 105 77 116 86 C 113 99 103 105 95 101 C 89 99 85 94 84 87 Z M 127 86 C 137 77 150 78 157 85 C 157 94 151 101 144 102 C 136 103 129 97 127 86 Z" />
              <ellipse cx="103" cy="89" rx="5.3" ry="7.4" />
              <ellipse cx="140" cy="88.5" rx="5.3" ry="7.4" />
              <path fill="var(--owl-cut)" d="M 100.5 85.5 L 102 84 L 103 86 L 101.5 87.5 Z M 137.5 85 L 139 83.5 L 140 85.5 L 138.5 87 Z" />
            </g>
            <path fill="var(--owl-cut)" d="M 117 95 L 127 95 L 122 108 Z" />
            <g fill="none" stroke="var(--owl-cut)" strokeWidth="1.45" strokeLinecap="round">
              <path d="M 89 106 L 98 111 M 105 112 L 114 116 M 133 115 L 141 111 M 149 107 L 154 103" />
            </g>
          </g>
          <g fill="none" stroke="currentColor" strokeWidth="3.2" strokeLinecap="round">
            <path d="M 102 179 L 101 187 M 108 180 L 108 188 M 138 178 L 139 186 M 144 176 L 146 184" />
          </g>
        </g>
      </svg>
      <figcaption className="home-owl__controls">
        <button type="button" disabled={reduced || !supported} onClick={() => playRef.current?.()} aria-label={running ? "Replay owl animation" : "Play owl animation"}>
          {running ? "Replay owl" : "Play owl"}
        </button>
        <button type="button" disabled={!running} onClick={() => stopRef.current?.()} aria-label="Stop owl animation">Stop</button>
        <span className="home-owl__status" role="status">
          {reduced ? "Still illustration · reduced motion" : running ? "Playing · 2.4 seconds" : "Still illustration"}
        </span>
      </figcaption>
    </figure>
  );
}
