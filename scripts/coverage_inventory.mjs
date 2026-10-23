// Read-only TypeScript AST inventory. No application code is executed.
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { createRequire } from 'node:module';
const root = process.cwd();
const require = createRequire(path.join(root, 'desktop/package.json'));
const ts = require('typescript');
const original = process.argv[2];
const short = text => text.replace(/\s+/g, ' ').trim();
const hash = text => crypto.createHash('sha256').update(text).digest('hex');
function files(dir) {
  return fs.readdirSync(dir, {withFileTypes:true}).flatMap(e => e.isDirectory() ? files(path.join(dir,e.name)) : /\.tsx?$/.test(e.name) ? [path.join(dir,e.name)] : []).sort();
}
function collect(base, scope) {
  const controls=[], sources={};
  for (const file of files(path.join(base,'src'))) {
    const relative=path.relative(base,file).replaceAll('\\','/');
    const source=fs.readFileSync(file,'utf8'); sources[relative]=hash(source);
    const sf=ts.createSourceFile(file,source,ts.ScriptTarget.Latest,true,file.endsWith('x')?ts.ScriptKind.TSX:ts.ScriptKind.TS);
    const duplicates=new Map();
    function spreadProperties(name,node) {
      for(let p=node.parent;p;p=p.parent) if(ts.isBlock(p)||ts.isSourceFile(p)) {
        for(const statement of p.statements||[]) {
          if(statement.pos>=node.pos)break;
          if(!ts.isVariableStatement(statement)||!(statement.declarationList.flags&ts.NodeFlags.Const))continue;
          const declaration=statement.declarationList.declarations.find(d=>ts.isIdentifier(d.name)&&d.name.text===name);
          if(declaration)return declaration.initializer&&ts.isObjectLiteralExpression(declaration.initializer)?declaration.initializer.properties:null;
        }
      }
      return null;
    }
    function add(node,tag,label,handlers,attributes={}) {
      let owner='module';
      for(let p=node.parent;p;p=p.parent) if((ts.isFunctionDeclaration(p)||ts.isVariableDeclaration(p)||ts.isMethodDeclaration(p))&&p.name){owner=p.name.getText(sf);break;}
      const normalized=short(node.getText(sf));
      const signature=hash([relative,owner,tag,normalized].join('\n'));
      const count=(duplicates.get(signature)||0)+1;duplicates.set(signature,count);
      controls.push({id:`${scope}:${signature.slice(0,20)}:${count}`,scope,file:relative,line:sf.getLineAndCharacterOfPosition(node.getStart(sf)).line+1,owner,tag,label:short(label).slice(0,240),handlers,attributes,signature});
    }
    function walk(node) {
      if(ts.isJsxElement(node)||ts.isJsxSelfClosingElement(node)) {
        const opening=ts.isJsxElement(node)?node.openingElement:node;
        const tag=opening.tagName.getText(sf), attrs={}; const handlers={};
        for(const a of opening.attributes.properties) if(ts.isJsxAttribute(a)) {
          const key=a.name.getText(sf), value=a.initializer?short(a.initializer.getText(sf)):'true';
          if(/^on[A-Z]/.test(key))handlers[key]=value;
          if(['disabled','title','aria-label','type','to','href','data-review-action'].includes(key))attrs[key]=value;
        }else if(ts.isJsxSpreadAttribute(a)) {
          const properties=ts.isIdentifier(a.expression)?spreadProperties(a.expression.text,opening):null;
          if(!properties)attrs['spread-unresolved']=short(a.expression.getText(sf));
          else for(const property of properties)if(ts.isPropertyAssignment(property)){
            const key=property.name.getText(sf).replace(/^['"]|['"]$/g,'');
            if(['disabled','title','aria-label','type','to','href','data-review-action'].includes(key))attrs[key]='{'+short(property.initializer.getText(sf))+'}';
            if(/^on[A-Z]/.test(key))handlers[key]='{'+short(property.initializer.getText(sf))+'}';
          }
        }
        if(['button','input','select','textarea','a','form','Link','NavLink','Modal','Drawer','Tabs','Switch','Table'].includes(tag)||Object.keys(handlers).length) {
          const label=attrs['aria-label']||attrs.title||(ts.isJsxElement(node)?node.children.map(c=>c.getText(sf)).join(' '):'');
          add(opening,tag,label,handlers,attrs);
        }
      }
      // Menu, navigation, tabs and context-menu items may be defined as objects.
      if(ts.isObjectLiteralExpression(node)) {
        const props={};
        for(const p of node.properties) if(ts.isPropertyAssignment(p))props[p.name.getText(sf).replaceAll('"','').replaceAll("'",'')]=p.initializer.getText(sf);
        if(props.label&&(props.path||props.key||props.onClick||props.action))add(node,'menu-item',props.label,Object.fromEntries(Object.entries(props).filter(([k])=>/^on[A-Z]/.test(k)||k==='action')),props);
      }
      ts.forEachChild(node,walk);
    }
    walk(sf);
  }
  return {controls,sources};
}
const desktop=collect(path.join(root,'desktop'),'desktop');
const template=collect(original,'template');
process.stdout.write(JSON.stringify({controls:[...desktop.controls,...template.controls],sources:{desktop:desktop.sources,template:template.sources}}));
