import type {LeadDto} from './contracts.ts';
/** Only the server's licensed HTTP projection may reach this component. */
export function point(row:Pick<LeadDto,'geometry'>):[number,number]|null{
 const g=row.geometry as {type?:unknown;coordinates?:unknown}|null;
 if(g?.type!=='Point'||!Array.isArray(g.coordinates)||g.coordinates.length!==2)return null;
 const [x,y]=g.coordinates;
 return typeof x==='number'&&typeof y==='number'&&Number.isFinite(x)&&Number.isFinite(y)&&x>=-180&&x<=180&&y>=-90&&y<=90?[x,y]:null;
}
