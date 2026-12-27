// ---- block 1 (turn 1) ----
// GenEval 2 case 24, "two blue cars". Two turns share a drawing function.
const backdrop=ctx.createLinearGradient(0,0,512,512);
backdrop.addColorStop(0,'#fff9ec'); backdrop.addColorStop(1,'#d9d4c6');
ctx.fillStyle=backdrop; ctx.fillRect(0,0,512,512);
state.coupe=(x,y,flip,tone)=>{
  ctx.save(); ctx.translate(x,y); ctx.scale(flip,1);
  const shape=(path,fill,stroke,lw=1)=>{
    const p=new Path2D(path);
    if(fill){ctx.fillStyle=fill;ctx.fill(p);}
    if(stroke){ctx.strokeStyle=stroke;ctx.lineWidth=lw;ctx.stroke(p);}
  };
  const oval=(a,b,r,h,c)=>{
    ctx.beginPath();ctx.ellipse(a,b,r,h,0,0,2*Math.PI);ctx.fillStyle=c;ctx.fill();
  };
  const ramp=(top,bottom,colors)=>{
    const g=ctx.createLinearGradient(0,top,0,bottom);
    colors.forEach(([u,c])=>g.addColorStop(u,c));return g;
  };
  ctx.lineJoin='round';ctx.lineCap='round';
  oval(0,65,204,10,'#4d433323');oval(-1,64,168,5,'#453c3348');
  shape('M-172 14H171V43H-172Z','#151f31');
  for (const c of [-120,121]) {
    oval(c,34,33,33,'#212129');oval(c,34,29,29,'#13151c');
    oval(c,34,23,23,'#b3b7bc');oval(c,34,20,20,'#3f4859');
    ctx.save();ctx.translate(c,34);
    for(let i=0;i<8;i++){
      ctx.rotate(Math.PI/4);
      shape('M-2 0L-4 -19L0 -20L4 0Z','#dce0de');
    }
    ctx.restore();oval(c,34,7,7,'#8992a1');oval(c,34,4,4,'#172239');
  }
  const body='M-193 24L-189 -8Q-188 -16 -168 -19L-119 -27L-73 -56Q-53 -67 3 -64Q30 -64 48 -53L100 -20Q174 -13 189 4L195 27L187 37L159 39C157 -14 83 -17 83 39L-82 39C-82 -16 -156 -12 -158 39L-186 35Z';
  shape(body,ramp(-65,40,[[0,'#9de6ff'],[.08,tone],[.39,'#103d88'],[.48,'#49afff'],[.58,tone],[.83,'#073983'],[1,tone]]),'#102c5b',2);
  shape('M-108 -24L-66 -52Q-56 -58 -20 -58L10 -57Q25 -57 41 -47L81 -20Z',
    ramp(-58,-20,[[0,'#a2c5d5'],[1,'#22364b']]),'#122439',4);
  shape('M-50 -55L-26 -56L-59 -26L-82 -26Z M23 -53L39 -45L12 -23L-9 -23Z','#ffffff40');
  shape('M-27 -59L-17 -58L-20 -21L-34 -21Z','#172436');
  shape('M-180 -6Q-100 -14 169 -4',null,'#b8eaff',1.5);
  shape('M-80 29L73 29L59 34H-76Z','#081f47');
  shape('M-36 -20L-40 10L-37 30M69 -19L76 -7L69 29',null,'#123465');
  shape('M-26 -4H-9',null,'#182943',4);
  shape('M-26 -5H-10',null,'#e3f0ff',1.5);
  shape('M54 -14L48 -23Q47 -29 63 -27Q72 -26 70 -20Z',tone,'#152e58',2);
  shape('M147 -5Q177 -4 188 6H165Z','#fff3cd','#223852');
  shape('M179 20L193 18L188 29H174Z','#122036');
  shape('M-190 -7L-164 -10L-173 3L-191 5Z','#ff6246','#132542');
  shape('M-195 21H-163L-166 29H-194Z','#d5dbdc','#1d2841');
  ctx.restore();
};
state.coupe(255,147,1,'#0e74d9');


// ---- block 2 (turn 2) ----
state.coupe(255,360,-1,'#288cdb');

