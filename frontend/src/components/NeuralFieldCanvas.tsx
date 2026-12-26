import { useEffect, useRef } from "react";

interface Particle {
  x: number;
  y: number;
  baseX: number;
  baseY: number;
  vx: number;
  vy: number;
  angle: number;
  radius: number;
  size: number;
  blue: boolean;
}

interface Wave {
  x: number;
  y: number;
  radius: number;
  alpha: number;
}

/**
 * Interactive Swiss Scientific generative particle field inspired by SYNAPSE:
 * Paper white (#F7F8FA), ink black (#101114), and scientific blue (#004CFF).
 * Features cursor repulsion, dynamic proximity links, and click propagation waves.
 */
export function NeuralFieldCanvas() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    let rafId = 0;
    let width = 0;
    let height = 0;
    const mouse = { x: -9999, y: -9999, active: false };
    const waves: Wave[] = [];
    const particles: Particle[] = [];
    const COUNT = 115;

    const resize = () => {
      const rect = canvas.getBoundingClientRect();
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = rect.width;
      height = rect.height;
      canvas.width = Math.max(1, Math.floor(width * dpr));
      canvas.height = Math.max(1, Math.floor(height * dpr));
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);

      particles.length = 0;
      const cx = width * 0.5;
      const cy = height * 0.5;
      const maxR = Math.min(width, height) * 0.37;

      for (let i = 0; i < COUNT; i++) {
        // Structured torus-knot / neural shell distribution
        const t = (i / COUNT) * Math.PI * 2;
        const ring = i % 3;
        const r = maxR * (0.42 + ring * 0.27 + (Math.random() - 0.5) * 0.14);
        const angle = t * (ring === 1 ? 2 : 1) + Math.random() * 0.25;
        const bx = cx + Math.cos(angle) * r;
        const by = cy + Math.sin(angle) * r * (0.72 + Math.sin(t * 3) * 0.12);
        particles.push({
          x: bx,
          y: by,
          baseX: bx,
          baseY: by,
          vx: 0,
          vy: 0,
          angle,
          radius: r,
          size: i % 5 === 0 ? 3.2 : 1.9,
          blue: i % 4 === 0,
        });
      }
    };

    const onMove = (e: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      mouse.x = e.clientX - rect.left;
      mouse.y = e.clientY - rect.top;
      mouse.active = true;
    };

    const onLeave = () => {
      mouse.active = false;
      mouse.x = -9999;
      mouse.y = -9999;
    };

    const onClick = (e: MouseEvent) => {
      const rect = canvas.getBoundingClientRect();
      waves.push({
        x: e.clientX - rect.left,
        y: e.clientY - rect.top,
        radius: 6,
        alpha: 0.9,
      });
    };

    resize();
    window.addEventListener("resize", resize);
    canvas.addEventListener("mousemove", onMove);
    canvas.addEventListener("mouseleave", onLeave);
    canvas.addEventListener("click", onClick);

    let time = 0;
    const render = () => {
      time += 0.006;
      ctx.fillStyle = "#F7F8FA";
      ctx.fillRect(0, 0, width, height);

      // Subtle Swiss coordinate grid
      ctx.strokeStyle = "#DDE1E8";
      ctx.lineWidth = 1;
      const step = 40;
      ctx.beginPath();
      for (let x = 0; x < width; x += step) {
        ctx.moveTo(x, 0);
        ctx.lineTo(x, height);
      }
      for (let y = 0; y < height; y += step) {
        ctx.moveTo(0, y);
        ctx.lineTo(width, y);
      }
      ctx.stroke();

      const cx = width * 0.5;
      const cy = height * 0.5;

      // Update wave rings
      for (let w = waves.length - 1; w >= 0; w--) {
        const wave = waves[w];
        wave.radius += 5.5;
        wave.alpha *= 0.965;
        ctx.beginPath();
        ctx.arc(wave.x, wave.y, wave.radius, 0, Math.PI * 2);
        ctx.strokeStyle = `rgba(0, 76, 255, ${wave.alpha})`;
        ctx.lineWidth = 1.5;
        ctx.stroke();
        if (wave.alpha < 0.03) waves.splice(w, 1);
      }

      // Physics update
      for (let i = 0; i < particles.length; i++) {
        const p = particles[i];
        const driftAngle = p.angle + time * (p.blue ? 0.85 : -0.45);
        const mod = 1 + Math.sin(time * 2.2 + i * 0.35) * 0.08;
        const targetX = cx + Math.cos(driftAngle) * p.radius * mod;
        const targetY = cy + Math.sin(driftAngle) * p.radius * 0.78 * mod;

        // Spring attraction back to evolving structure
        p.vx += (targetX - p.x) * 0.025;
        p.vy += (targetY - p.y) * 0.025;

        // Cursor repulsion
        if (mouse.active) {
          const dx = p.x - mouse.x;
          const dy = p.y - mouse.y;
          const dist = Math.hypot(dx, dy);
          if (dist < 130 && dist > 1) {
            const force = (1 - dist / 130) * 1.4;
            p.vx += (dx / dist) * force;
            p.vy += (dy / dist) * force;
          }
        }

        // Propagation wave impulse
        for (const wave of waves) {
          const dx = p.x - wave.x;
          const dy = p.y - wave.y;
          const dist = Math.hypot(dx, dy);
          if (Math.abs(dist - wave.radius) < 26 && dist > 1) {
            p.vx += (dx / dist) * 0.9 * wave.alpha;
            p.vy += (dy / dist) * 0.9 * wave.alpha;
          }
        }

        p.vx *= 0.86;
        p.vy *= 0.86;
        p.x += p.vx;
        p.y += p.vy;
      }

      // Connections
      let linkCount = 0;
      const maxLink = 105;
      for (let i = 0; i < particles.length; i++) {
        for (let j = i + 1; j < particles.length; j++) {
          const a = particles[i];
          const b = particles[j];
          const dist = Math.hypot(a.x - b.x, a.y - b.y);
          if (dist < maxLink) {
            linkCount++;
            const alpha = (1 - dist / maxLink) * (a.blue || b.blue ? 0.38 : 0.16);
            ctx.strokeStyle =
              a.blue || b.blue
                ? `rgba(0, 76, 255, ${alpha})`
                : `rgba(16, 17, 20, ${alpha})`;
            ctx.lineWidth = a.blue && b.blue ? 1.15 : 0.7;
            ctx.beginPath();
            ctx.moveTo(a.x, a.y);
            ctx.lineTo(b.x, b.y);
            ctx.stroke();
          }
        }
      }

      // Draw crisp particle nodes
      for (const p of particles) {
        ctx.fillStyle = p.blue ? "#004CFF" : "#101114";
        ctx.fillRect(p.x - p.size * 0.5, p.y - p.size * 0.5, p.size, p.size);
      }

      // Minimal Swiss telemetry readout
      ctx.font = "600 10px 'JetBrains Mono', monospace";
      ctx.fillStyle = "#646975";
      ctx.fillText(`NODES:${particles.length}  LINKS:${linkCount}  CLICK:PULSE  HOVER:REPEL`, 24, height - 20);

      rafId = requestAnimationFrame(render);
    };

    rafId = requestAnimationFrame(render);

    return () => {
      cancelAnimationFrame(rafId);
      window.removeEventListener("resize", resize);
      canvas.removeEventListener("mousemove", onMove);
      canvas.removeEventListener("mouseleave", onLeave);
      canvas.removeEventListener("click", onClick);
    };
  }, []);

  return <canvas ref={canvasRef} className="h-full w-full cursor-crosshair" />;
}
