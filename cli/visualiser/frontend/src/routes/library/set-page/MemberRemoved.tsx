import type { PageNotice } from "../../../api/types";
import { BackToSet } from "./BackToSet";
import { Notice } from "./Notice";

export function MemberRemoved({ projectPath }: { projectPath: string }) {
  const notice: PageNotice = {
    tone: "warn",
    title: "Document removed",
    body: [
      { kind: "code", text: projectPath },
      {
        kind: "plain",
        text: " was deleted from disk while you were reading it.",
      },
    ],
    link: null,
  };
  return (
    <Notice notice={notice}>
      <BackToSet />
    </Notice>
  );
}
