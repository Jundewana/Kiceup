// Daftar video: id komposisi (= nama folder public/<id>/ berisi data.json) → komponen.
// Satu video = satu folder src/videos/<id>/Video.tsx yang ditulis Claude Code (skill racik-animasi / racik-footage).
import React from 'react';
import {Video as T53_01} from './T53-01/Video';
import {Video as T53_02} from './T53-02/Video';
import {Video as T53_03} from './T53-03/Video';
import {Video as T53_06} from './T53-06/Video';
import {Video as T53_07} from './T53-07/Video';
import {Video as T53_08} from './T53-08/Video';
import {Video as T53_09} from './T53-09/Video';
import {Video as T53_10} from './T53-10/Video';

export const VIDEO: Record<string, React.FC> = {
  'T53-01': T53_01,
  'T53-02': T53_02,
  'T53-03': T53_03,
  'T53-06': T53_06,
  'T53-07': T53_07,
  'T53-08': T53_08,
  'T53-09': T53_09,
  'T53-10': T53_10,
};
