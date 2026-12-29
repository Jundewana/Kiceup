// Daftar video: id komposisi (= nama folder public/<id>/ berisi data.json) → komponen.
// Satu video = satu folder src/videos/<id>/Video.tsx yang ditulis Claude Code (skill racik-animasi / racik-footage).
import React from 'react';
import {Video as T53_01} from './T53-01/Video';
import {Video as T53_06} from './T53-06/Video';
import {Video as T53_07} from './T53-07/Video';

export const VIDEO: Record<string, React.FC> = {
  'T53-01': T53_01,
  'T53-06': T53_06,
  'T53-07': T53_07,
};
