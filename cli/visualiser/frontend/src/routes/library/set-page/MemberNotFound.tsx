import type { PageNotice } from "../../../api/types";
import { BackToSet } from "./BackToSet";
import { Notice } from "./Notice";

interface MemberNotFoundProps {
  setId: string;
  path: string;
}

export function MemberNotFound({ setId, path }: MemberNotFoundProps) {
  const notice: PageNotice = {
    tone: "neutral",
    title: "No document at this path",
    body: [
      { kind: "plain", text: `${setId} has no member at ` },
      { kind: "code", text: path },
      { kind: "plain", text: "." },
    ],
    link: null,
  };
  return (
    <Notice notice={notice}>
      <BackToSet />
    </Notice>
  );
}
