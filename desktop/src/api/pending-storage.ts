// Pending command IDs must outlive a WebView window. Never persist payloads or tokens.
export function pendingStorage<T>(key:string){
 const local=()=>globalThis.localStorage,legacy=()=>globalThis.sessionStorage;
 return {
  read():T|null{
   const saved=local().getItem(key),old=legacy().getItem(key);
   if(saved&&old&&saved!==old)throw Error('pending_storage_conflict');
   if(old&&!saved){local().setItem(key,old);if(local().getItem(key)!==old)throw Error('pending_storage_unavailable');legacy().removeItem(key);}
   return JSON.parse(saved||old||'null') as T|null;
  },
  save(value:T|null){
   if(value){const data=JSON.stringify(value);local().setItem(key,data);if(local().getItem(key)!==data)throw Error('pending_storage_unavailable');legacy().removeItem(key);}
   else {local().removeItem(key);legacy().removeItem(key);if(local().getItem(key)||legacy().getItem(key))throw Error('pending_storage_unavailable');}
  },
 };
}
