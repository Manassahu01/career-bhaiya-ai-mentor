import React, { useEffect, useState } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { useDialogFocus } from './useDialogFocus';
import { BrandMark, Icon } from './Icon';
import { EDITORIAL_EASE } from './MotionPrimitives';

export interface StartupProbeState {
  predictorSettled: boolean;
  mentorSettled: boolean;
  authSettled: boolean;
}

interface BrandStartupLoaderProps {
  probes: StartupProbeState;
}

const REVEAL_GRACE_MS = 180;

/** Reveal only for pending startup probes. The user can enter the workspace immediately. */
export const BrandStartupLoader: React.FC<BrandStartupLoaderProps> = ({ probes }) => {
  const [graceElapsed, setGraceElapsed] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const reducedMotion = useReducedMotion();
  const allSettled = probes.predictorSettled && probes.mentorSettled && probes.authSettled;

  useEffect(() => {
    if (allSettled) {
      setDismissed(true);
      return;
    }

    const graceTimer = window.setTimeout(() => setGraceElapsed(true), REVEAL_GRACE_MS);

    return () => window.clearTimeout(graceTimer);
  }, [allSettled]);

  const show = !dismissed && graceElapsed && !allSettled;
  const dialogRef = useDialogFocus(show, () => setDismissed(true));
  const completedCount =
    Number(probes.predictorSettled) + Number(probes.mentorSettled) + Number(probes.authSettled);
  const completionPercent = Math.round(completedCount * 100 / 3);

  const statusMessage = !probes.mentorSettled
    ? 'Checking assistant availability…'
    : !probes.predictorSettled
      ? 'Checking the placement model…'
      : 'Opening your workspace…';

  return (
    <AnimatePresence>
      {show && (
        <motion.div
          className="startup-loader"
          ref={dialogRef}
          role="dialog"
          aria-modal="true"
          aria-label="Initializing Career Bhaiya workspace"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0, transition: { duration: 0.25, ease: EDITORIAL_EASE } }}
        >
          <motion.div
            className="startup-loader__grid"
            aria-hidden="true"
            animate={{ opacity: reducedMotion ? 0.35 : [0.35, 0.6, 0.35] }}
            transition={reducedMotion ? { duration: 0 } : { duration: 4.5, repeat: Infinity, ease: 'easeInOut' }}
          />
          <motion.div
            className="startup-loader__card"
            initial={{ opacity: 0, y: 14, scale: 0.98 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -10, scale: 0.98 }}
            transition={{ duration: 0.32, ease: EDITORIAL_EASE }}
          >
            <div className="startup-loader__brand">
              <motion.div
                initial={{ scale: 0.85, rotate: -6 }}
                animate={{ scale: 1, rotate: 0 }}
                transition={{ duration: 0.4, ease: EDITORIAL_EASE }}
              >
                <BrandMark size={40} />
              </motion.div>
              <div>
                <div className="startup-loader__wordmark">Career Bhaiya</div>
                <div className="startup-loader__tagline">Learn. Build. Become.</div>
              </div>
            </div>

            <div className="startup-loader__progress-wrap">
              <div className="startup-loader__status-row">
                <span>{statusMessage}</span>
                <span className="startup-loader__pct">{completionPercent}%</span>
              </div>
              <div className="startup-loader__track" role="progressbar" aria-label="Workspace initialization" aria-valuenow={completionPercent} aria-valuemin={0} aria-valuemax={100}>
                <motion.div
                  className="startup-loader__fill"
                  initial={false}
                  animate={{ width: `${completionPercent}%` }}
                  transition={{ duration: 0.28, ease: EDITORIAL_EASE }}
                />
              </div>
            </div>

            <ul className="startup-loader__checks" aria-label="Initialization milestones">
              <li className={probes.mentorSettled ? 'is-done' : 'is-active'}>
                <Icon name={probes.mentorSettled ? 'check' : 'zap'} size={13} />
                <span>Assistant availability check</span>
              </li>
              <li className={probes.predictorSettled ? 'is-done' : 'is-active'}>
                <Icon name={probes.predictorSettled ? 'check' : 'activity'} size={13} />
                <span>Placement model check</span>
              </li>
              <li className={probes.authSettled ? 'is-done' : 'is-active'}>
                <Icon name={probes.authSettled ? 'check' : 'layers'} size={13} />
                <span>Guest workspace</span>
              </li>
            </ul>

              <button
                type="button"
                className="btn btn--quiet btn--sm startup-loader__skip"
                onClick={() => setDismissed(true)}
              >
                Open workspace now
              </button>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
};
