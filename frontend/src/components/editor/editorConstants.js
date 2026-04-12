/** 地形类型 */
export const TERRAIN_TYPES = ['plain', 'hill', 'mountain', 'highland', 'river', 'jungle', 'forest']

/** 各地形默认高度 (米) */
export const TERRAIN_DEFAULT_HEIGHT = {
  plain: 10,
  hill: 250,
  mountain: 1000,
  highland: 500,
  river: 0,
  jungle: 10,
  forest: 30,
}

/** 各地形默认后勤等级 [0,1] */
export const TERRAIN_DEFAULT_LOGISTICS = {
  plain: 0.7,
  hill: 0.5,
  mountain: 0.2,
  highland: 0.55,
  river: 0.4,
  jungle: 0.2,
  forest: 0.3,
}

/** 地形基础运输水平 */
export const TERRAIN_TRANSPORT_BASE = {
  plain: 0.7,
  hill: 0.5,
  mountain: 0.2,
  highland: 0.55,
  river: 0.4,
  jungle: 0.2,
  forest: 0.3,
}

/** 交通设施运输加成 */
export const TRANSPORT_BONUSES = { bridge: 0.7, road: 0.4, railway: 0.5 }

export function calcTransportationLevel(terrain, transportation) {
  let base = TERRAIN_TRANSPORT_BASE[terrain] ?? 0.5
  if (transportation && TRANSPORT_BONUSES[transportation]) {
    base = Math.min(1, base + TRANSPORT_BONUSES[transportation])
  }
  return Math.max(0, Math.min(1, base))
}
