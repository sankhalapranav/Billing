import { useEffect, useState } from "react";
import { isOffline, subscribeOfflineStatus } from "./offlineStatus";

export function useOnlineStatus(): boolean {
  const [offline, setOffline] = useState(isOffline);
  useEffect(() => subscribeOfflineStatus(setOffline), []);
  return offline;
}
