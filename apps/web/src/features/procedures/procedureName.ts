// 名前が . か .. の手順は、URL のパスが読み替えられるので、画面では開けない
export function isOpenableName(name: string): boolean {
  return name !== "." && name !== "..";
}
