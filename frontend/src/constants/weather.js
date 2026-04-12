/** 天气类型中文名称 */
export const WEATHER_NAMES = {
  clear: '晴',
  cloudy: '多云',
  overcast: '阴',
  fog: '雾',
  light_rain: '小雨',
  heavy_rain: '大雨',
  light_snow: '小雪',
  heavy_snow: '大雪',
  freezing: '严寒',
}

/** 获取天气显示文案 */
export function getWeatherLabel(weather) {
  if (weather == null || weather === '') return '-'
  return WEATHER_NAMES[weather] ?? weather
}
