import React from 'react';

type Shape = readonly [string, Readonly<Record<string, string | number>>];

const p = (d: string): Shape => ['path', { d }];
const line = (x1: number, y1: number, x2: number, y2: number): Shape => ['line', { x1, y1, x2, y2 }];
const poly = (points: string): Shape => ['polyline', { points }];

const SHAPES = {
  calendar: [['rect', {x:3,y:5,width:18,height:16,rx:2}], line(7,3,7,7), line(17,3,17,7), line(3,10,21,10)],
  sun: [
    ['circle', { cx: 12, cy: 12, r: 4 }],
    p('M12 2v2'), p('M12 20v2'), p('m4.93 4.93 1.41 1.41'), p('m17.66 17.66 1.41 1.41'),
    p('M2 12h2'), p('M20 12h2'), p('m6.34 17.66-1.41 1.41'), p('m19.07 4.93-1.41 1.41'),
  ],
  moon: [p('M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z')],
  monitor: [
    ['rect', { x: 2, y: 3, width: 20, height: 14, rx: 2 }],
    line(8, 21, 16, 21), line(12, 17, 12, 21),
  ],
  send: [p('m22 2-7 20-4-9-9-4Z'), p('M22 2 11 13')],
  stop: [['rect', { x: 6, y: 6, width: 12, height: 12, rx: 2, fill: 'currentColor' }]],
  plus: [p('M5 12h14'), p('M12 5v14')],
  trash: [
    p('M3 6h18'), p('M19 6v14c0 1-1 2-2 2H7c-1 0-2-1-2-2V6'), p('M8 6V4c0-1 1-2 2-2h4c1 0 2 1 2 2v2'),
    line(10, 11, 10, 17), line(14, 11, 14, 17),
  ],
  copy: [
    ['rect', { x: 8, y: 8, width: 14, height: 14, rx: 2, ry: 2 }],
    p('M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2'),
  ],
  check: [poly('20 6 9 17 4 12')],
  book: [
    p('M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z'),
    p('M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z'),
  ],
  briefcase: [
    ['rect', { x: 2, y: 7, width: 20, height: 14, rx: 2, ry: 2 }],
    p('M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16'),
  ],
  pencil: [p('M17 3a2.85 2.83 0 1 1 4 4L7.5 20.5 2 22l1.5-5.5Z'), p('m15 5 4 4')],
  trend: [poly('22 7 13.5 15.5 8.5 10.5 2 17'), poly('16 7 22 7 22 13')],
  heart: [
    p('M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z'),
  ],
  chevronRight: [p('m9 18 6-6-6-6')],
  chevronLeft: [p('m15 18-6-6 6-6')],
  chevronDown: [p('m6 9 6 6 6-6')],
  arrowRight: [line(5, 12, 19, 12), poly('12 5 19 12 12 19')],
  activity: [p('M22 12h-4l-3 9L9 3l-3 9H2')],
  message: [p('M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z')],
  grid: [
    ['rect', { x: 3, y: 3, width: 7, height: 7 }], ['rect', { x: 14, y: 3, width: 7, height: 7 }],
    ['rect', { x: 14, y: 14, width: 7, height: 7 }], ['rect', { x: 3, y: 14, width: 7, height: 7 }],
  ],
  compass: [
    ['circle', { cx: 12, cy: 12, r: 10 }],
    ['polygon', { points: '16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76' }],
  ],
  layers: [
    ['polygon', { points: '12 2 2 7 12 12 22 7 12 2' }], poly('2 17 12 22 22 17'), poly('2 12 12 17 22 12'),
  ],
  map: [
    ['polygon', { points: '3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21' }],
    line(9, 3, 9, 18), line(15, 6, 15, 21),
  ],
  bookmark: [p('m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z')],
  settings: [
    ['circle', { cx: 12, cy: 12, r: 3 }],
    p('M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 0 1 0 2.83 2 2 0 0 1-2.83 0l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-2 2 2 2 0 0 1-2-2v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 0 1-2.83 0 2 2 0 0 1 0-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1-2-2 2 2 0 0 1 2-2h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 0 1 0-2.83 2 2 0 0 1 2.83 0l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 2-2 2 2 0 0 1 2 2v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 0 1 2.83 0 2 2 0 0 1 0 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 2 2 2 2 0 0 1-2 2h-.09a1.65 1.65 0 0 0-1.51 1z'),
  ],
  user: [
    p('M19 21v-2a4 4 0 0 0-4-4H9a4 4 0 0 0-4 4v2'),
    ['circle', { cx: 12, cy: 7, r: 4 }],
  ],
  search: [
    ['circle', { cx: 11, cy: 11, r: 8 }],
    p('m21 21-4.3-4.3'),
  ],
  menu: [line(4, 12, 20, 12), line(4, 6, 20, 6), line(4, 18, 20, 18)],
  x: [line(18, 6, 6, 18), line(6, 6, 18, 18)],
  sidebar: [
    ['rect', { x: 3, y: 3, width: 18, height: 18, rx: 2 }],
    line(9, 3, 9, 21),
  ],
  github: [
    p('M15 22v-4a4.8 4.8 0 0 0-1-3.5c3 0 6-2 6-5.5.08-1.25-.27-2.48-1-3.5.28-1.15.28-2.35 0-3.5 0 0-1 0-3 1.5-2.64-.5-5.36-.5-8 0C6 2 5 2 5 2c-.3 1.15-.3 2.35 0 3.5A5.403 5.403 0 0 0 4 9c0 3.5 3 5.5 6 5.5-.39.49-.68 1.05-.85 1.65-.17.6-.22 1.23-.15 1.85v4'),
    p('M9 18c-4.51 2-5-2-7-2'),
  ],
  fileText: [
    p('M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z'),
    poly('14 2 14 8 20 8'), line(16, 13, 8, 13), line(16, 17, 8, 17),
  ],
  alert: [
    p('m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3'),
    p('M12 9v4'), p('M12 17h.01'),
  ],
  info: [['circle', { cx: 12, cy: 12, r: 10 }], p('M12 16v-4'), p('M12 8h.01')],
  refresh: [
    p('M3 12a9 9 0 0 1 9-9 9.75 9.75 0 0 1 6.74 2.74L21 8'), p('M21 3v5h-5'),
    p('M21 12a9 9 0 0 1-9 9 9.75 9.75 0 0 1-6.74-2.74L3 16'), p('M8 16H3v5'),
  ],
  reset: [p('M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8'), p('M3 3v5h5')],
  spark: [['path', { d: 'M12 2L14.6 9.4L22 12L14.6 14.6L12 22L9.4 14.6L2 12L9.4 9.4L12 2Z', fill: 'currentColor', stroke: 'none' }]],
  globe: [
    ['circle', { cx: 12, cy: 12, r: 10 }],
    line(2, 12, 22, 12),
    p('M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z'),
  ],
  externalLink: [
    p('M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6'),
    poly('15 3 21 3 21 9'),
    line(10, 14, 21, 3),
  ],
  arrowUpRight: [line(7, 17, 17, 7), poly('7 7 17 7 17 17')],
  command: [
    p('M18 3a3 3 0 0 0-3 3v12a3 3 0 0 0 3 3 3 3 0 0 0 3-3 3 3 0 0 0-3-3H6a3 3 0 0 0-3 3 3 3 0 0 0 3 3 3 3 0 0 0 3-3V6a3 3 0 0 0-3-3 3 3 0 0 0-3 3 3 3 0 0 0 3 3h12a3 3 0 0 0 3-3 3 3 0 0 0-3-3z'),
  ],
  columns: [
    ['rect', { x: 3, y: 3, width: 18, height: 18, rx: 2 }],
    line(12, 3, 12, 21),
  ],
  zap: [p('M13 2 3 14h9l-1 8 10-12h-9l1-8z')],
} as const satisfies Record<string, readonly Shape[]>;

export type IconName = keyof typeof SHAPES;

interface IconProps {
  name: IconName;
  size?: number;
  className?: string;
}

export const Icon: React.FC<IconProps> = ({ name, size = 18, className }) => {
  const shapes = SHAPES[name] as readonly Shape[];
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.65}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={className ? `icon ${className}` : 'icon'}
      aria-hidden="true"
      focusable="false"
    >
      {shapes.map(([tag, attrs], i) => React.createElement(tag, { ...attrs, key: i }))}
    </svg>
  );
};

export const BrandMark: React.FC<{ size?: number }> = ({ size = 28 }) => (
  <svg width={size} height={size} viewBox="0 0 32 32" className="brand__svg" aria-hidden="true" focusable="false">
    <path fill="#E98965" d="M12 3h17l-6 6H13l-6 7 5 7h9l-6 6H9L0 16z"/><path fill="#E98965" d="M18 12h13L18 25v-7h-6z"/>
  </svg>
);
