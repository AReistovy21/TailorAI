// Derived from LearnHarness (AGPL-3.0, Amos Blomqvist, github.com/amosblomqvist/learnharness) components/ai-elements/message.tsx; see NOTICE.md.
// The Markdown/LaTeX renderer of the teaching transcript: Streamdown with math (KaTeX), code and remark-breaks.
import { memo, type ComponentProps } from 'react';
import { cjk } from '@streamdown/cjk';
import { code } from '@streamdown/code';
import { createMathPlugin } from '@streamdown/math';
import remarkBreaks from 'remark-breaks';
import { defaultRehypePlugins, Streamdown, type PluginConfig, type StreamdownProps } from 'streamdown';
import 'katex/dist/katex.min.css';
import { cn } from '@/lib/utils';
import { mdComponents } from './md-blocks';

// remark-breaks rides in a plugin slot: Streamdown's bare `remarkPlugins` prop would replace remark-gfm.
export const streamdownPlugins = {
  code,
  math: createMathPlugin({ singleDollarTextMath: true }),
  cjk: { ...cjk, remarkPluginsAfter: [...cjk.remarkPluginsAfter, remarkBreaks] },
} as unknown as PluginConfig;

// Model output must not load remote images (a rendered image URL sends data out with no click):
// keep Streamdown's raw -> sanitize -> harden pipeline and allow no image prefix.
const [hardenPlugin, hardenOptions] = defaultRehypePlugins.harden as [unknown, Record<string, unknown>];
export const streamdownRehypePlugins = Object.values({
  ...defaultRehypePlugins,
  harden: [hardenPlugin, { ...hardenOptions, allowedImagePrefixes: [] }],
}) as NonNullable<StreamdownProps['rehypePlugins']>;

export type MessageResponseProps = ComponentProps<typeof Streamdown> & {
  /** Text still arriving: only then are unfinished Markdown constructs repaired. */
  streaming?: boolean;
};

export const MessageResponse = memo(function MessageResponse({
  className,
  children,
  streaming = false,
  mode,
  parseIncompleteMarkdown,
  ...props
}: MessageResponseProps) {
  const renderMode = mode ?? (streaming ? 'streaming' : 'static');
  return (
    <Streamdown
      className={cn('lh-prose size-full [&>*:first-child]:mt-0 [&>*:last-child]:mb-0', className)}
      components={mdComponents}
      plugins={streamdownPlugins}
      rehypePlugins={streamdownRehypePlugins}
      mode={renderMode}
      parseIncompleteMarkdown={parseIncompleteMarkdown ?? renderMode === 'streaming'}
      {...props}
    >
      {children}
    </Streamdown>
  );
});
