// A tutor answer: Markdown, with the first closed `artifact` block shown as an ArtifactFrame.
import { MessageResponse } from '@/components/markdown/MessageResponse';
import { splitArtifact } from '../lib/artifacts';
import { ArtifactFrame } from './ArtifactFrame';

export function TutorMessage({ content, streaming = false }: { content: string; streaming?: boolean }) {
  const split = splitArtifact(content);
  if (!split) return <MessageResponse streaming={streaming}>{content}</MessageResponse>;
  return (
    <>
      {split.before.trim() ? <MessageResponse>{split.before}</MessageResponse> : null}
      <ArtifactFrame html={split.html} />
      {split.after.trim() ? <MessageResponse streaming={streaming}>{split.after}</MessageResponse> : null}
    </>
  );
}
