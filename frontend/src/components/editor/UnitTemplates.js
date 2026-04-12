import { UNIT_TYPE_NAMES } from '../../constants/status'

/** 默认单位模板 */
export const DEFAULT_UNIT_TEMPLATES = [
  { party: 'red', type: 'infantry', level: 'company', number: 120, name: '红方步兵连', experience: 0.5, morale: 0.8, organization_level: 0.8, supplies: 500, status: 'ready_for_combat' },
  { party: 'red', type: 'mechanized_infantry', level: 'company', number: 120, name: '红方机步连', experience: 0.7, morale: 0.8, organization_level: 0.8, supplies: 1000, status: 'ready_for_combat' },
  { party: 'red', type: 'tank', level: 'company', number: 12, name: '红方坦克连', experience: 0.8, morale: 0.8, organization_level: 0.8, supplies: 1500, status: 'ready_for_combat' },
  { party: 'red', type: 'artillery', level: 'company', number: 6, name: '红方炮兵连', experience: 0.8, morale: 0.8, organization_level: 0.8, supplies: 2000, status: 'ready_for_combat' },
  { party: 'red', type: 'special_forces', level: 'company', number: 100, name: '红方特种兵连', experience: 0.85, morale: 0.8, organization_level: 0.8, supplies: 400, status: 'ready_for_combat' },
  { party: 'red', type: 'drone', level: 'company', number: 30, name: '红方无人机连', experience: 0.8, morale: 0.8, organization_level: 0.8, supplies: 500, status: 'ready_for_combat' },
  { party: 'red', type: 'electronic_warfare', level: 'company', number: 10, name: '红方电子战连', experience: 0.8, morale: 0.8, organization_level: 0.8, supplies: 500, status: 'ready_for_combat' },
  { party: 'blue', type: 'infantry', level: 'company', number: 120, name: '蓝方步兵连', experience: 0.5, morale: 0.8, organization_level: 0.8, supplies: 500, status: 'ready_for_combat' },
  { party: 'blue', type: 'mechanized_infantry', level: 'company', number: 120, name: '蓝方机步连', experience: 0.7, morale: 0.8, organization_level: 0.8, supplies: 1000, status: 'ready_for_combat' },
  { party: 'blue', type: 'tank', level: 'company', number: 12, name: '蓝方坦克连', experience: 0.8, morale: 0.8, organization_level: 0.8, supplies: 1500, status: 'ready_for_combat' },
  { party: 'blue', type: 'artillery', level: 'company', number: 6, name: '蓝方炮兵连', experience: 0.8, morale: 0.8, organization_level: 0.8, supplies: 2000, status: 'ready_for_combat' },
  { party: 'blue', type: 'special_forces', level: 'company', number: 100, name: '蓝方特种兵连', experience: 0.85, morale: 0.8, organization_level: 0.8, supplies: 400, status: 'ready_for_combat' },
  { party: 'blue', type: 'drone', level: 'company', number: 30, name: '蓝方无人机连', experience: 0.8, morale: 0.8, organization_level: 0.8, supplies: 500, status: 'ready_for_combat' },
  { party: 'blue', type: 'electronic_warfare', level: 'company', number: 10, name: '蓝方电子战连', experience: 0.8, morale: 0.8, organization_level: 0.8, supplies: 500, status: 'ready_for_combat' },
]

let unitStampCounter = 0

/** 从模板生成单位实例（自动生成 name） */
export function createUnitFromTemplate(template) {
  unitStampCounter += 1
  return {
    ...template,
    name: template.name ? `${template.name}-${unitStampCounter}` : `${template.party === 'red' ? '红方' : '蓝方'}${UNIT_TYPE_NAMES[template.type] || template.type}-${unitStampCounter}`,
  }
}
