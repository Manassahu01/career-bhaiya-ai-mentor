import React from 'react';
import { StatusBannerMessage } from '../../types';
import { Icon } from './Icon';

interface StatusBannerProps {
  banner: StatusBannerMessage | null;
}

export const StatusBanner: React.FC<StatusBannerProps> = ({ banner }) => {
  return (
    <div id="notice" className="banner" role="alert" hidden={!banner}>
      <Icon name="alert" size={18} />
      <div className="banner__body">
        <strong id="noticeTitle">{banner?.title || ''}</strong>
        <span id="noticeText">{banner?.message || ''}</span>
      </div>
    </div>
  );
};
