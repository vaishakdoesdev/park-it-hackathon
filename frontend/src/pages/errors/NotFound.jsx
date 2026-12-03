import { Link } from 'react-router-dom';
import Button from '../../components/common/Button';
import { Compass, Home, HelpCircle } from 'lucide-react';

export default function NotFound() {
  return (
    <div className="min-h-[70vh] flex flex-col items-center justify-center text-center p-6 space-y-4 animate-fade-in">
      <div className="w-16 h-16 rounded-2xl bg-[#F3F4F6] text-[#09090B] flex items-center justify-center">
        <HelpCircle className="w-7 h-7" />
      </div>

      <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-[#09090B]">
        404
      </h1>

      <h2 className="text-lg font-bold text-[#09090B]">
        Parking Bay or Route Not Found
      </h2>

      <p className="text-xs sm:text-sm text-[#71717A] max-w-sm">
        The page or location you requested is not available in our Mysore registry.
      </p>

      <div className="pt-2 flex items-center gap-3">
        <Link to="/home">
          <Button variant="primary" icon={Home}>
            Return Home
          </Button>
        </Link>
        <Link to="/explore">
          <Button variant="outline" icon={Compass}>
            Explore Hubs
          </Button>
        </Link>
      </div>
    </div>
  );
}
