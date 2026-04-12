/** 兵种中文名称 */
export const UNIT_TYPE_NAMES = {
  infantry: '步兵',
  mechanized_infantry: '机械化步兵',
  tank: '坦克',
  special_forces: '特种部队',
  artillery: '炮兵',
  drone: '无人机',
  air_defense: '防空',
  electronic_warfare: '电子战',
}

export function getTypeLabel(type) {
  return UNIT_TYPE_NAMES[type] || type || '-'
}

/** 兵种排序顺序（用于列表展示） */
export const UNIT_TYPE_ORDER = [
  'infantry',
  'mechanized_infantry',
  'tank',
  'special_forces',
  'artillery',
  'drone',
  'air_defense',
  'electronic_warfare',
]

export function getTypeSortIndex(type) {
  const i = UNIT_TYPE_ORDER.indexOf(type || 'infantry')
  return i >= 0 ? i : UNIT_TYPE_ORDER.length
}

/** 单位状态中文名称 */
export const STATUS_NAMES = {
  ready_for_combat: '准备战斗',
  defending: '防御',
  constructing_fortifications: '构筑工事',
  marching: '行军',
  attacking: '进攻',
  resupplying: '补给',
  reorganizing: '整编',
  retreating: '撤退',
  advance_scouting: '前出侦察',
  reserve: '预备',
  combat_ready: '战斗就绪',
  destroyed: '已摧毁',
  combat_incapable: '丧失战斗力',
}

export function getStatusLabel(status) {
  return STATUS_NAMES[status] || status || '-'
}

/** 指令类型中文名称 */
export const COMMAND_TYPE_NAMES = {
  standby: '待命',
  defend: '防御',
  fortify: '构筑工事',
  march: '行军',
  attack: '进攻',
  reorganize: '整编',
  retreat: '撤退',
  scout: '侦察',
}

export function getCommandLabel(commandType) {
  return COMMAND_TYPE_NAMES[commandType] || commandType || '-'
}

/** 游戏阶段中文名称 */
export const PHASE_LABELS = {
  awaiting_red: '等待红方',
  awaiting_blue: '等待蓝方',
  round_ready: '回合就绪',
  game_over: '推演结束',
}

export function getPhaseLabel(phase) {
  return PHASE_LABELS[phase] || phase || '-'
}
