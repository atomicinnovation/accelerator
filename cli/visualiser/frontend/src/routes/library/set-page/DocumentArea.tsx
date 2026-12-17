import type { SetPageDocument, SetResponse } from "../../../api/types";
import type { OpenDocumentReading } from "../../../api/use-open-document";
import { DocumentLoadingState } from "./DocumentLoadingState";
import { useDocumentPanePlace } from "./document-pane";
import { MemberNotFound } from "./MemberNotFound";
import { MemberView } from "./MemberView";
import { Notice } from "./Notice";
import { UnreadableDocument } from "./UnreadableDocument";

interface DocumentAreaProps {
  set: SetResponse;
  page: SetPageDocument | null;
  reading: OpenDocumentReading;
}

export function DocumentArea({ set, page, reading }: DocumentAreaProps) {
  useDocumentPanePlace(reading.openMember);
  return (
    <>
      {page?.banner && <Notice notice={page.banner} />}
      <OpenDocumentShown set={set} page={page} reading={reading} />
    </>
  );
}

function OpenDocumentShown({ set, page, reading }: DocumentAreaProps) {
  const { openDocument } = reading;
  switch (openDocument.shows) {
    case "loading":
      return <DocumentLoadingState />;
    case "member":
      return (
        <MemberView
          key={reading.openMember}
          set={set}
          path={openDocument.path}
          presentation={page?.members.find(
            (member) => member.path === openDocument.path,
          )}
          body={reading.body}
        />
      );
    case "no-member-at":
      return <MemberNotFound setId={set.set.id} path={openDocument.path} />;
    case "unreadable":
      return <UnreadableDocument />;
    case "nothing":
      return null;
  }
}
