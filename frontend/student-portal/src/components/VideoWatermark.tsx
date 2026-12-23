import { cn } from '@/lib/utils';

interface VideoWatermarkProps {
  contact: string;
  className?: string;
}

export default function VideoWatermark({ contact, className }: VideoWatermarkProps) {
  return (
    <div
      className={cn(
        'absolute inset-0 pointer-events-none select-none overflow-hidden z-10',
        className
      )}
    >
      <span className="absolute top-4 right-4 text-white/20 text-sm -rotate-12">
        {contact}
      </span>
      <span className="absolute bottom-4 left-4 text-white/20 text-sm -rotate-12">
        {contact}
      </span>
    </div>
  );
}
