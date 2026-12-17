import type { PageNotice } from "../../../api/types";
import { BackToSet } from "./BackToSet";
import { Notice } from "./Notice";

const UNREADABLE: PageNotice = {
  tone: "error",
  title: "Something went wrong loading this document",
  body: [{ kind: "plain", text: "We couldn’t load this document right now." }],
  link: null,
};

export function UnreadableDocument() {
  return (
    <Notice notice={UNREADABLE}>
      <BackToSet />
    </Notice>
  );
}
