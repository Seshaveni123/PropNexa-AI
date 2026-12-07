import React from 'react';

interface PropNexaLogoProps {
  size?: 'sm' | 'md' | 'lg';
  variant?: 'full' | 'icon';
  light?: boolean;
  className?: string;
}

export const PropNexaLogo: React.FC<PropNexaLogoProps> = ({
  size = 'md',
  variant = 'full',
  light = false,
  className = '',
}) => {
  const sizes = {
    sm: { box: 'w-8 h-8 rounded-lg', svg: 'w-4 h-4', text: 'text-base' },
    md: { box: 'w-9 h-9 rounded-xl', svg: 'w-5 h-5', text: 'text-lg' },
    lg: { box: 'w-11 h-11 rounded-xl', svg: 'w-6 h-6', text: 'text-2xl' },
  }[size];

  return (
    <div className={`inline-flex items-center gap-2.5 select-none ${className}`}>
      <div
        className={`${sizes.box} bg-gradient-to-br from-propnexa-500 to-slate-900 flex items-center justify-center shadow-glow-sm shrink-0 ring-1 ring-white/15`}
      >
        <svg
          className={sizes.svg}
          viewBox="0 0 24 24"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            d="M4 11L12 4L20 11V20H15V14.5H9V20H4V11Z"
            stroke="white"
            strokeWidth="2"
            strokeLinejoin="round"
          />
          <circle cx="12" cy="9.5" r="1.4" fill="#FBBF24" />
        </svg>
      </div>
      {variant === 'full' && (
        <div className="flex flex-col leading-none">
          <span
            className={`font-display font-bold tracking-tight ${sizes.text} ${
              light ? 'text-white' : 'text-slate-900'
            }`}
          >
            Prop<span className={light ? 'text-propnexa-300' : 'text-propnexa-600'}>Nexa</span>
          </span>
        </div>
      )}
    </div>
  );
};
