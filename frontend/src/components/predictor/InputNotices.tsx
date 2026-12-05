import React from 'react';
import { InputNoticeItem } from '../../types';
import { NOTICE_TITLES } from './presets';

interface InputNoticesProps {
  warnings: InputNoticeItem[];
  hidden: boolean;
}

export const InputNotices: React.FC<InputNoticesProps> = ({ warnings, hidden }) => {
  return (
    <div id="inputNotices" className="notices-box" role="status" aria-live="polite" hidden={hidden}>
      <h4>Notices about this input</h4>
      <ul id="noticeList">
        {warnings.map((w, idx) => (
          <li key={idx}>
            <b>{NOTICE_TITLES[w.code] || 'Notice'}</b>: <span>{w.message}</span>
          </li>
        ))}
      </ul>
      <p className="notices-box__foot">
        These checks flag unusual values compared with the training rows; they are not a validated
        out-of-distribution detector and not a confidence or reliability score.
      </p>
    </div>
  );
};
