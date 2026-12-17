#version 330
uniform sampler2D scene;
uniform sampler2D hands;
uniform sampler3D volume;
uniform vec2 size;
uniform vec4 balls[3]; // center, radius, strength
uniform vec4 motion[3]; // effect type, velocity direction, trail length in pixels
uniform int count;
uniform float seconds;
uniform vec4 wave;
uniform float bounce;
uniform bool anime;
uniform float impact;
out vec4 outColor;
float sat(float v){return clamp(v,0.,1.);}
float bell(float x){return exp(-x*x);}
float noise3(vec3 p){return textureLod(volume,p/48.,0.).r*2.-1.;}
mat2 rot(float a){float c=cos(a),s=sin(a);return mat2(c,s,-s,c);}
float turbulence(vec3 p){
    return noise3(p)*.58+noise3(p*2.21+7.)*.27+noise3(p*4.68-11.)*.15;
}
vec3 hue(int j){
    return j==0 ? vec3(.013,.24,1.) : j==1 ? vec3(1.,.028,.008) : vec3(.43,.034,1.);
}
float sparks(vec2 p,float t,int j){
    float d=length(p);
    if(d>2.4 || d<.57)return 0.;
    float a=atan(p.y,p.x)/6.2831853;
    vec2 pol=vec2(a*47.+d*(j==0?6.:.8)+.22*sin(13.*a+3.*d+t),d*4.9+t*(j==0?4.5:-5.1));
    vec2 tile=floor(pol);
    float seed=fract(sin(dot(tile,vec2(12.98,78.233)))*4321.);
    vec2 u=fract(pol)-.5;
    u.x+=.29*sin(22.*seed);
    u.y+=.23*cos(43.*seed);
    return smoothstep(.59,.95,seed)*exp(-u.x*u.x*140.-u.y*u.y*(21.+120.*fract(seed*37.)))*bell((d-1.1)/.58);
}
void main(){
    vec2 px=gl_FragCoord.xy;
    vec2 uv=px/size;
    vec2 mask=texture(hands,uv).rg;
    vec3 film=vec3(0.),spill=vec3(0.);
    vec2 offset=impact*vec2(cos(seconds*71.),sin(seconds*65.))*size.x*.0026;
    float pass=1.,coverage=0.;
    float time=seconds;
    if(wave.z>1.){
        vec2 radial=px-wave.xy;
        float dif=(length(radial)-wave.z)/(4.+wave.z*.047);
        float wavefront=bell(dif)*wave.w;
        offset+=normalize(radial+vec2(.001))*wavefront*7.;
        film+=vec3(.20,.095,.32)*wavefront*.3;
        coverage+=wavefront;
    }
    for(int i=0;i<3;i++){
        if(i>=count)break;
        vec4 b=balls[i], m=motion[i];
        int j=int(m.x+.1);
        float R=max(2.,b.z);
        vec2 p=(px-b.xy)/R;
        float d=length(p);
        float t=time+float(j)*4.;
        vec3 color=hue(j);
        vec3 hot=j==0?vec3(.31,.82,1.):j==1?vec3(1.,.42,.16):vec3(.88,.49,1.);
        if(m.w>0.){
            vec2 w=m.yz;
            float lengthPx=-dot(px-b.xy,w);
            float u=lengthPx/m.w;
            if(u>0. && u<1.){
                float side=dot(px-b.xy,vec2(w.y,-w.x))/R;
                float width=.58*(1.-u*.72);
                float turbulent=noise3(vec3(u*16.,side*5.,t*4.));
                float ribbon=bell((side+.24*turbulent)/width)*(1.-u)*(1.-u);
                film+=color*ribbon*(1.4+.75*turbulent)+hot*bell(side/.13)*.4*(1.-u);
                pass*=1.-.65*ribbon;
                coverage+=ribbon;
            }
        }
        if(d>4.2)continue;
        float strength=b.w;
        vec2 n=p/max(.001,d);
        float fall=smoothstep(0.,1.,1.-d/4.2);
        float jitter=noise3(vec3(p*2.2,t*.9));
        float light=fall/(1.+1.68*d*d);
        float fingers=mask.x;
        float rr=d+.034*jitter;
        // Near the fingertips, narrow highlights are brighter on the side facing the source.
        vec2 stepUV=n*max(R*.12,2.)/size;
        float facing=max(0.,texture(hands,uv+stepUV).r-texture(hands,uv-stepUV).r);
        spill+=color*light*strength*(.24+fingers*3.6+facing*4.5)*bounce;
        coverage+=strength*fall;
        if(anime){
            float ang=atan(p.y,p.x);
            float pull=sin(ang*7.+3.*time+3.*d);
            float stroke=0.;
            float phase=fract(t*.82);
            if (j==0){
                // Curved, tapered brush strokes sweep in towards the dark core.
                float k=ang*5.+d*5.8+t*4.1+jitter*.32;
                stroke=bell(sin(k)*23.)*bell((d-1.08)/.5)*smoothstep(-.32,.92,sin(ang*3.-d*6.+time));
                stroke+=.7*bell((rr-.89+.045*pull)/.014)*(.5+.5*sin(4.*ang+t*4.));
            }else if(j==1){
                float burst=fract(t*.82+d*.06);
                float l=1.+1.15*burst;
                stroke=bell((rr-l)/.017)*(1.-burst)*(.54+.46*sin(ang*3.+t));
                stroke+=1.4*bell(p.y/.012)*bell(p.x/1.75);
                stroke+=bell(p.x/.016)*bell(p.y/.72);
                stroke+=.92*pow(abs(cos(ang*13.+.17*sin(5.*ang+t))),38.)*bell((d-.92)/.46)*smoothstep(.1,.82,sin(7.*ang-t*6.));
            }else{
                float broken=turbulence(vec3(p*2.4,time*1.6));
                stroke=bell(sin(ang*2.+t*.75+d*1.9+broken*1.65)*31.)*bell((d-1.)/.72)*2.4;
                stroke+=bell((d-.83+jitter*.055)/.019)*1.1;
            }
            float cracks=pow(abs(sin(ang*17.+.33*sin(ang*13.))),76.)*bell((d-1.73)/1.03);
            stroke+=impact*(cracks*2.2+bell(p.y/.029)*bell(p.x/2.3));
            stroke*=strength*(1.-smoothstep(2.66,3.94,d));
            film+=mix(color,hot,.52)*stroke*2.3;
            pass*=1.-.84*sat(stroke);
            offset+=n*R*(j==0?-.28:.13)*strength*bell((d-1.)/.54);
            pass*=1.-strength*.38*bell((d-.88)/.13);
        }
        if(d>2.55)continue;
        float bloom=.39*bell(d/1.37)+.22*bell(d/.92);
        float density=0.,bright=0.,arc=0.;
        float grain=noise3(vec3(px*.22,t*3.));
        if(d<1.38){
            // Integrate a rotating, evolving emissive medium in camera space.
            float trans=1.;
            float span=sqrt(max(0.,1.38*1.38-d*d));
            float dz=2.*span/22.;
            vec2 spin=rot((j==0?1.1:-.72)*t)*p;
            for(int sampleNo=0;sampleNo<22;sampleNo++){
                float z=span-(float(sampleNo)+.5+grain*.27)*dz;
                vec3 q=vec3(spin,z);
                float rad=length(q);
                q.yz=rot(.65*t)*q.yz;
                q.xy=rot(rad*(j==0?4.8:1.35))*q.xy;
                vec3 flow=q*(j==1?3.8:2.7)+vec3(.26*t,-.38*t,.45*t);
                float f=turbulence(flow+noise3(flow*.74)*.8);
                float surface=rad+f*(j==1?.33:.245);
                float mist=bell((surface-.71)/.24);
                float threads=bell((surface-.72)/.036);
                float lobe=smoothstep(-.29,.51,f);
                float layer=mist*(.34+1.6*lobe)+threads*(.44+lobe*2.);
                if(j==0)layer+=bell((surface-.45)/.08)*.55;
                if(j==2)layer+=bell((surface-.55)/.051)*.75;
                density+=trans*layer*dz;
                bright+=trans*layer*layer*dz;
                trans*=exp(-layer*dz*1.43);
            }
            float shell=bell((rr-.78)/.025);
            float core=bell(d/(j==1?.185:.14));
            if(j==0){
                float vortex=sin(3.*atan(p.y,p.x)+d*12.+t*4.+1.8*jitter+2.*turbulence(vec3(p*4.,t)));
                arc+=.43*bell(vortex/.24)*bell((d-.57)/.35);
                arc+=1.05*bell((d-.32+jitter*.051)/.021);
                bright*=.54+.48*smoothstep(.24,.56,d);
                bright+=.34*core;
            }else if(j==1){
                float burst=fract(.77*t);
                arc+=bell((rr-.35-.77*burst)/.025)*(1.-burst)*.85;
                bright+=core*2.15+.1*shell;
            }else{
                bright+=core*1.8;
                arc+=.42*shell;
            }
        }
        if(j==2 && d>.22 && d<1.93){
            float bolt=turbulence(vec3(p*3.,t*1.7));
            float angle=atan(p.y,p.x)*3.+t*.88;
            arc+=bell((sin(angle+bolt*1.35+d*1.3))/.058)*bell((d-.93)/.45)*1.48;
        }
        float rim=bell((rr-.73)/.28);
        float warp=j==0?-.16:j==1?.088:-.075;
        offset+=n*R*(warp+.044*jitter)*rim*strength*(1.-fingers*.73);
        float particles=sparks(p,t,j);
        float flecks=sparks(rot(1.74)*p*1.22,t*.67+3.3,j);
        particles+=.92*flecks;
        float lens=j==0?1.-.95*(1.-smoothstep(.14,.33,d+jitter*.046)):1.;
        if (j==1) bright+=1.7*bell(d/.108);
        float flare=bell(p.y/.024)*bell(p.x/1.19)*(j==1?.32:.082);
        float occlude=(j==1?.14:.76)*mask.y*smoothstep(.51,.86,d);
        float alpha=strength*(1.-occlude);
        float body=sat((1.-smoothstep(.54,1.05,rr))+.45*density);
        pass*=1.-alpha*(.999*body+.058*bell((d-1.)/.4));
        vec3 lightOut=color*(.84*density+bright*1.12+bloom*.38+arc*.58+particles*.86);
        lightOut+=hot*(max(0.,bright-.42)*.32+flare+arc*.71+.48*particles);
        lightOut+=vec3(1.)*(.034*bright*bright+.14*arc*arc);
        lightOut*=lens;
        lightOut+=hot*.66*particles;
        if(j==0)lightOut+=color*.55*bell((d-.33+.037*jitter)/.14);
        if(j==2)lightOut+=vec3(.8,.02,.18)*(.5+.5*sin(t*2.+p.y*4.))*rim*.4;
        if(anime){
            float ink=.62+.32*smoothstep(.31,.38,bright)+.40*smoothstep(.65,.71,bright);
            lightOut*=ink;
            lightOut+=color*(.35+impact*.65)*bell((rr-.69)/.39);
            if(j==0) lightOut*=.19+.81*smoothstep(.18,.33,d);
            if(j==1) lightOut+=hot*bell(d/.15)*1.95;
            if(j==2) lightOut+=vec3(.82,.42,1.)*bell(d/.22)*1.8;
        }
        film+=lightOut*alpha*(1.-smoothstep(1.93,2.54,d));
    }
    vec3 raw=texture(scene,uv+offset/size).rgb;
    if(impact<.0001 && coverage<.0001 && dot(film,film)<.00001){outColor=vec4(raw,1.);return;}
    vec3 base=raw*raw;
    if(anime)base*=1.-.22*sat(coverage)-.12*impact;
    float lum=dot(base,vec3(.2126,.7152,.0722));
    // Exposure headroom for pale walls and windows. Compress highlights smoothly.
    base*=pass*(1.-.19*sat(coverage)*lum);
    vec3 energy=film+spill*(.30+.82*sqrt(lum));
    vec3 rgb=1.-(1.-base)*exp(-energy);
    float grain=(fract(52.982*fract(dot(px,vec2(.06711,.00584))+seconds*.1))-.5)*.015;
    rgb+=grain*min(1.,coverage)*sqrt(max(rgb,0.));
    outColor=vec4(sqrt(max(rgb,0.)),1.);
}
