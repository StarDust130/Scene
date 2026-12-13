export function Brand(){
 return <span className="brand"><img src="/logo.png" alt=""/>scene.</span>
}
export function Art({name,size=120}:{name:string;size?:number}){
 return <img className="art" src={`/assets/${name}.webp`} alt="" width={size} height={size} style={{aspectRatio:'1',objectFit:'contain'}}/>
}
