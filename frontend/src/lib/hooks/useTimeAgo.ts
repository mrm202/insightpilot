import { useCallback } from 'react';

export function useTimeAgo() {
  const getTimeAgo = useCallback((dateString: string): string => {
    const date = new Date(dateString);
    const now = new Date();
    const diffInSeconds = Math.floor((now.getTime() - date.getTime()) / 1000);

    if (diffInSeconds < 60) {
      return 'now';
    } else if (diffInSeconds < 3600) {
      const mins = Math.floor(diffInSeconds / 60);
      return `${mins} ${mins === 1 ? 'min' : 'mins'} ago`;
    } else if (diffInSeconds < 86400) {
      const hours = Math.floor(diffInSeconds / 3600);
      return `${hours} ${hours === 1 ? 'hour' : 'hours'} ago`;
    } else {
      const days = Math.floor(diffInSeconds / 86400);
      return `${days} ${days === 1 ? 'day' : 'days'} ago`;
    }
  }, []);

  return getTimeAgo;
}

// Example usage:
// const getTimeAgo = useTimeAgo();
// return (
//   <div>
//     <p>{getTimeAgo("2025-12-15T17:28:39.745815")}</p>
//     <p>{getTimeAgo("2025-12-14T10:15:20.123456")}</p>
//     <p>{getTimeAgo("2025-12-10T08:30:00.000000")}</p>
//   </div>
// );