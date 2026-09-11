import type { CharacterData } from '../api/client'

/** 骨架期的默认调查员（正式的角色卡创建流程后续提供）。 */
export const DEFAULT_CHARACTER: CharacterData = {
  name: '爱德华·卡特',
  occupation: '私家侦探',
  age: 32,
  attrs: {
    力量: 50,
    体质: 60,
    体型: 55,
    敏捷: 65,
    外貌: 45,
    智力: 70,
    意志: 60,
    教育: 65,
  },
  skills: {
    侦查: 50,
    聆听: 40,
    心理学: 35,
    图书馆: 45,
    射击: 30,
    格斗: 35,
  },
  hp: 12,
  hp_max: 12,
  san: 55,
  san_max: 60,
  mp: 10,
  mp_max: 10,
}

export const DEFAULT_CAMPAIGN = {
  title: '迷雾中的灯塔',
  scenario: '迷雾中的灯塔',
  chapter: '第 1 章 · 阿卡姆',
}

export const WELCOME_TEXT =
  '……1925 年，阿卡姆。你站在密斯卡托尼克河畔的旧宅前，门缝里透出昏黄的灯光，空气里浮着海盐与腐败的气味。\n\n调查员，你的故事由此开始。'
