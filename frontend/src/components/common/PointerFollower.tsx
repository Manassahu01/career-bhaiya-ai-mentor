import React, { useEffect, useRef } from 'react';
import { motion, useMotionValue, useSpring } from 'framer-motion';

export function PointerFollower() {
  const ring = useRef<HTMLDivElement>(null);
  const x = useMotionValue(-100),
    y = useMotionValue(-100);
  const left = useSpring(x, { stiffness: 520, damping: 38 });
  const top = useSpring(y, { stiffness: 520, damping: 38 });
  useEffect(() => {
    const media = window.matchMedia(
      '(pointer: fine) and (hover: hover) and (prefers-reduced-motion: no-preference)',
    );
    const move = (event: PointerEvent) => {
      if (!media.matches || event.pointerType !== 'mouse' || !ring.current) return;
      const target =
        event.target instanceof Element ? event.target.closest('a,button,[role="tab"],summary') : null;
      ring.current.dataset.context = target?.tagName.toLowerCase() ?? '';
      x.set(event.clientX);
      y.set(event.clientY);
    };
    const hide = () => {
      if (ring.current) ring.current.dataset.context = '';
    };
    document.addEventListener('pointermove', move, { passive: true });
    document.addEventListener('pointerleave', hide);
    return () => {
      document.removeEventListener('pointermove', move);
      document.removeEventListener('pointerleave', hide);
    };
  }, [x, y]);
  return (
    <motion.div ref={ring} aria-hidden="true" className="pointer-follower" style={{ x: left, y: top }} />
  );
}
