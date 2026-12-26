// Coordinates in the two five-panel illustration sheets, independent of API ordering.
export const portraits = [
  "su-shi",
  "li-qingzhao",
  "du-fu",
  "charles-darwin",
  "bi-sheng",
  "fan-zhongyan",
  "wang-anshi",
  "sima-guang",
  "su-zhe",
  "abraham-lincoln",
];
export function artOrder(slug: string) {
  const index = portraits.indexOf(slug);
  return index < 0 ? portraits.length : index;
}
