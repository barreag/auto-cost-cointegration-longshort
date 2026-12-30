// Validate every view of the static HTML maps without network access.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
for (const file of ['oem_suppliers','market_map']){
 const html=fs.readFileSync('results/'+file+'.html','utf8');
 const elements={};
 function node(){return {style:{},innerHTML:'',value:'0',appendChild(){},replaceChildren(){},add(){},setAttribute(){}}}
 const document={getElementById(id){return elements[id]??=node()},createElement:node,querySelector(){return null}};
 const c={document,Option:function(){}};
 vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],c);
 const model=vm.runInNewContext('model',c);
 assert.equal(Object.keys(model.data).length,model.focus?494:2850);
 const choices=model.focus?[['OEM','Supplier']]:['All',...Object.keys(model.groups)].flatMap(a=>['All',...Object.keys(model.groups)].map(b=>[a,b]));
 for (const [a,b] of choices){
   elements.rows.value=a;elements.cols.value=b;
   for(let t=0;t<2;t++)for(let m=0;m<4;m++)for(const lim of [1,.05,.1,.2]){
     elements.limit.value=lim;
     elements.period.value=t;elements.measure.value=m;c.render();
     if(a==='OEM' && b==='Supplier' && lim===.2 && m===2){
       assert(elements.hits.textContent.startsWith(t===0?'92 of 494':'105 of 494'));
     }
     const h=elements.matrix.innerHTML;
     assert(!/NaN|undefined/.test(h));
     assert.equal((h.match(/<button/g)||[]).length,c.members(a).length*c.members(b).length-c.members(a).filter(x=>c.members(b).includes(x)).length);
   }
 }
 console.log(file,choices.length*32,'views checked');
}
