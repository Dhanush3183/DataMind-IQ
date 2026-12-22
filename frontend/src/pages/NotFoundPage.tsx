import { ArrowLeft } from 'lucide-react';
import { Link } from 'react-router-dom';
import { ErrorState } from '@/components/common/ErrorState';
import { buttonVariants } from '@/components/ui/button';

export default function NotFoundPage() {
  return (
    <ErrorState
      title="Page not found"
      description="The route you tried to open does not exist in this DataMind IQ workspace."
      action={
        <Link to="/" className={buttonVariants({ variant: 'default' })}>
          <ArrowLeft className="h-4 w-4" aria-hidden="true" />
          Back to Overview
        </Link>
      }
    />
  );
}
