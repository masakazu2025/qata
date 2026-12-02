// 保存・名前を直す・消すができた後の移り先。
// 履歴の今の場所を置き換え、「戻る」で保存し終えた画面や、もうない手順の画面に戻らないようにする
import { useNavigate } from "@tanstack/react-router";

import { isOpenableName } from "./procedureName";

export function useLeaveTo() {
  const navigate = useNavigate();
  const toList = () => void navigate({ to: "/", replace: true });
  /** 画面で開けない名前（. と ..）の手順は、一覧に移る */
  const toProcedure = (name: string) => {
    if (!isOpenableName(name)) {
      toList();
      return;
    }
    void navigate({
      to: "/procedures/$name",
      params: { name },
      replace: true,
    });
  };
  return { toList, toProcedure };
}
