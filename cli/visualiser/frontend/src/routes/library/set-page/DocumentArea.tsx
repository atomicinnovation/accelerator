import { projectPathOf } from "../../../api/open-document";
import type {
  PageMemberPresentation,
  SetPageDocument,
  SetResponse,
} from "../../../api/types";
import type { OpenDocumentReading } from "../../../api/use-open-document";
import { DocumentLoadingState } from "./DocumentLoadingState";
import { MemberNotFound } from "./MemberNotFound";
import { MemberRemoved } from "./MemberRemoved";
import { MemberView } from "./MemberView";
import type { BodyPart } from "./member-body";
import { Notice } from "./Notice";
import { UnreadableDocument } from "./UnreadableDocument";
import { useDocumentPanePlace } from "./use-document-pane-place";
import {
  type ComposedBody,
  memberBodyPageOf,
  useMemberBody,
} from "./use-member-body";

interface DocumentAreaProps {
  set: SetResponse;
  page: SetPageDocument | null;
  reading: OpenDocumentReading;
}

export function DocumentArea({ set, page, reading }: DocumentAreaProps) {
  const presentation = presentationOf(page, reading);
  const body = useMemberBody(
    reading.openMember,
    reading.body,
    memberBodyPageOf(reading.lookup, presentation),
  );
  useDocumentPanePlace(reading.openMember, partsOf(body));
  return (
    <>
      {page?.banner && <Notice notice={page.banner} />}
      <OpenDocumentShown
        set={set}
        reading={reading}
        presentation={presentation}
        body={body}
      />
    </>
  );
}

interface OpenDocumentShownProps {
  set: SetResponse;
  reading: OpenDocumentReading;
  presentation: PageMemberPresentation | undefined;
  body: ComposedBody;
}

function OpenDocumentShown({
  set,
  reading,
  presentation,
  body,
}: OpenDocumentShownProps) {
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
          presentation={presentation}
          body={body}
        />
      );
    case "no-member-at":
      return <MemberNotFound setId={set.set.id} path={openDocument.path} />;
    case "removed":
      return (
        <MemberRemoved projectPath={projectPathOf(set, openDocument.path)} />
      );
    case "unreadable":
      return <UnreadableDocument />;
    case "nothing":
      return null;
  }
}

function presentationOf(
  page: SetPageDocument | null,
  { openDocument }: OpenDocumentReading,
): PageMemberPresentation | undefined {
  if (openDocument.shows !== "member") return undefined;
  return page?.members.find((member) => member.path === openDocument.path);
}

function partsOf(body: ComposedBody): BodyPart[] | undefined {
  return body.composed === "parts" ? body.parts : undefined;
}
