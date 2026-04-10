'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';

const LINKS = [
  { href: '/',         label: 'Overview'  },
  { href: '/dashboard', label: 'Dashboard' },
  { href: '/system',   label: 'System'    },
];

export default function Nav() {
  const pathname = usePathname();

  return (
    <nav className="sticky top-0 z-50 border-b border-brand-ash bg-brand-offBlack/90 backdrop-blur-sm">
      <div className="max-w-[1400px] mx-auto px-6 md:px-14 lg:px-20 h-12 flex items-center justify-between">

        {/* Wordmark */}
        <Link
          href="/"
          className="font-display text-xl text-brand-gold tracking-widest uppercase leading-none"
        >
          NDCH-SH
        </Link>

        {/* Links */}
        <ul className="flex items-center gap-6">
          {LINKS.map(({ href, label }) => {
            const active = pathname === href;
            return (
              <li key={href}>
                <Link
                  href={href}
                  className={`font-mono text-[10px] tracking-[0.3em] uppercase transition-colors duration-200 ${
                    active
                      ? 'text-brand-gold'
                      : 'text-brand-white/40 hover:text-brand-white/80'
                  }`}
                >
                  {label}
                </Link>
              </li>
            );
          })}
        </ul>

      </div>
    </nav>
  );
}
