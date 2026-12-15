import http from 'node:http'
import {readFileSync} from 'node:fs'
import {randomBytes,randomInt,createHash,timingSafeEqual} from 'node:crypto'
import {createInterface} from 'node:readline'
import {pathToFileURL} from 'node:url'
const page=readFileSync(new URL('Start-Lounge-TV.html',import.meta.url))
const digest=v=>createHash('sha256').update(v).digest('hex')
export function service(origin,clock=Date.now){
 if(!/^https:\/\/[a-zA-Z0-9.-]+$/.test(origin)&&!/^http:\/\/127\.0\.0\.1:\d+$/.test(origin)) throw Error('Configure dedicated HTTPS origin')
 const tokens=new Map()
 const sweep=()=>{for(const [key,item] of tokens) if(item.end<=clock())tokens.delete(key)}
 function issue({name,device,prepared,user,password}){
  sweep()
  if(typeof name!=='string'||!name.trim()||name.length>55||!Number.isInteger(device)||device<0||device>8||typeof prepared!=='boolean')throw Error('Invalid household')
  if((user||password)&&(!user||!password||typeof user!=='string'||typeof password!=='string'||device>2))throw Error('Confirm TV model and both TV credentials')
  const token=randomBytes(32).toString('base64url'),pin=String(randomInt(10000000,100000000))
  tokens.set(digest(token),{pin,end:clock()+3600000,tries:5,data:{name,device,prepared,user,password}})
  return {url:origin+'/#'+token,pin}
 }
 const server=http.createServer(async(req,res)=>{
  const reply=(status,value='',type='application/json')=>{
   res.writeHead(status,{'Content-Type':type,'Cache-Control':'private, no-store','Referrer-Policy':'no-referrer','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"})
   res.end(value)
  }
  if(req.headers.host!==new URL(origin).host)return reply(403)
  if(req.url==='/'&&req.method==='GET')return reply(200,page,'text/html; charset=utf-8')
  if(req.url!=='/claim'||req.method!=='POST'||req.headers.origin!==origin||req.headers['content-type']!=='application/json')return reply(403)
  try{
   let raw=''
   for await(const part of req){raw+=part;if(raw.length>512)return reply(413)}
   const {token,pin}=JSON.parse(raw)
   sweep()
   const key=digest(token),item=tokens.get(key)
   if(!item)return reply(403)
   if(--item.tries<=0)tokens.delete(key)
   if(typeof pin!=='string'||!/^\d{8}$/.test(pin)||!timingSafeEqual(Buffer.from(pin),Buffer.from(item.pin)))return reply(403)
   tokens.delete(key)
   reply(200,JSON.stringify(item.data))
  }catch{reply(400)}
 })
 const timer=setInterval(sweep,60000);timer.unref();server.once('close',()=>clearInterval(timer))
 return {issue,server}
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
 const app=service(process.env.ORIGIN||'http://127.0.0.1:8871')
 app.server.listen(8871,'127.0.0.1')
 for await(const line of createInterface({input:process.stdin})){
  try{console.log(JSON.stringify(app.issue(JSON.parse(line))))}catch{console.error('Invalid household')}
 }
}
