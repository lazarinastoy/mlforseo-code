import { notFound } from 'next/navigation';
import { marked } from 'marked';
import { getPost, getSite } from '../../../lib/content';
import { RelatedPosts } from '../../../components/RelatedPosts';
import { MentionedIn } from '../../../components/MentionedIn';

// Every post is generated at build time; unknown slugs 404 instead of rendering on demand.
export const dynamicParams = false;

export function generateStaticParams() {
  return getSite().posts.map((p) => ({ slug: p.slug }));
}

export async function generateMetadata({ params }: PageProps<'/blog/[slug]'>) {
  const { slug } = await params;
  const post = getPost(slug);
  return post ? { title: post.title, description: post.description } : {};
}

export default async function PostPage({ params }: PageProps<'/blog/[slug]'>) {
  const { slug } = await params;
  const post = getPost(slug);
  if (!post) notFound();
  const { related, mentions } = getSite();

  return (
    <article>
      <h1>{post.title}</h1>
      <div dangerouslySetInnerHTML={{ __html: await marked.parse(post.body ?? '') }} />
      <RelatedPosts links={related[post.slug]} />
      <MentionedIn title={post.title} mentions={mentions[post.slug]} />
    </article>
  );
}
