import Link from 'next/link';
import type { ReactNode } from 'react';

export const metadata = { title: 'Build-time internal linking: Next.js example' };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en-GB">
      <body style={{ fontFamily: 'system-ui, sans-serif', maxWidth: 720, margin: '2rem auto', padding: '0 1rem', lineHeight: 1.6 }}>
        <header>
          <Link href="/">Example blog</Link>
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}
