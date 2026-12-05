import React from 'react';
import { motion } from 'framer-motion';

export const EDITORIAL_EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];

export const STAGGER_CONTAINER_VARIANTS = {
  hidden: {},
  visible: {
    transition: {
      staggerChildren: 0.045,
      delayChildren: 0.02,
    },
  },
};

export const STAGGER_ITEM_VARIANTS = {
  hidden: { opacity: 0, y: 10 },
  visible: {
    opacity: 1,
    y: 0,
    transition: {
      duration: 0.24,
      ease: EDITORIAL_EASE,
    },
  },
};

interface EditorialStageProps {
  id: string;
  className: string;
  dataView: string;
  ariaLabelledBy: string;
  visible: boolean;
  children: React.ReactNode;
}

/**
 * Keeps workspace views mounted cleanly for background tasks (e.g. active SSE streams
 * and predictor runtime probes) while animating transitions via GPU transform + opacity.
 */
export const EditorialStage: React.FC<EditorialStageProps> = ({
  id,
  className,
  dataView,
  ariaLabelledBy,
  visible,
  children,
}) => {
  return (
    <motion.section
      id={id}
      className={className}
      data-view={dataView}
      aria-labelledby={ariaLabelledBy}
      hidden={!visible}
      initial={false}
      animate={visible ? { opacity: 1, y: 0 } : { opacity: 0, y: 8 }}
      transition={{ duration: 0.22, ease: EDITORIAL_EASE }}
    >
      {children}
    </motion.section>
  );
};

export const StaggerGroup: React.FC<{
  className?: string;
  children: React.ReactNode;
  active?: boolean;
}> = ({ className, children, active = true }) => (
  <motion.div
    className={className}
    variants={STAGGER_CONTAINER_VARIANTS}
    initial="hidden"
    animate={active ? 'visible' : 'hidden'}
  >
    {children}
  </motion.div>
);

export const StaggerItem: React.FC<{
  className?: string;
  children: React.ReactNode;
}> = ({ className, children }) => (
  <motion.div className={className} variants={STAGGER_ITEM_VARIANTS}>
    {children}
  </motion.div>
);

export const AnimatedProgressBar: React.FC<{
  percent: number;
  className?: string;
  label?: string;
}> = ({ percent, className = 'progress-track', label }) => {
  const clamped = Math.max(0, Math.min(100, percent));
  return (
    <div
      className={className}
      role="progressbar"
      aria-valuenow={clamped}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={label}
    >
      <motion.div
        className="progress-track__fill"
        initial={false}
        animate={{ width: `${clamped}%` }}
        transition={{ duration: 0.38, ease: EDITORIAL_EASE }}
      />
    </div>
  );
};
