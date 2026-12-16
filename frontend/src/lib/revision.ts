export function revisionRequestsVocals(instruction: string) {
  if (/(?:纯音乐|纯器乐|不要人声|无人声|不要演唱|去掉人声|去除人声)/.test(instruction)) return false
  return /(?:演唱|人声|歌声|歌手|独唱|合唱|咬字|唱腔|男声|女声|多人唱|声音.{0,6}唱)/.test(instruction)
}
