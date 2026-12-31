/* Optimal-parse BLZ (DS code compression) stream encoder.
 * Input: reversed data to compress. Output: LZ stream in reversed-domain
 * order (same as ndspy _lzCommon.compress output), plus ignorable
 * amounts (trailing items after max-savings point, for passthrough cut).
 * Match rules match ndspy: len 3..18, distance 3..0x1002, source fully
 * before current position (non-overlapping). Cost: literal 1 byte,
 * match 2 bytes, flag byte per 8 items. DP over (pos, items-in-block).
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdint.h>
static unsigned char *data;
static int n;
static unsigned hash3(int p){return ((data[p]<<10)^(data[p+1]<<5)^data[p+2])&0xFFFF;}
int main(int argc,char**argv){
 if(argc<3)return 2;
 FILE*f=fopen(argv[1],"rb"); if(!f)return 1;
 fseek(f,0,SEEK_END); n=(int)ftell(f); fseek(f,0,SEEK_SET);
 data=malloc(n); if(fread(data,1,n,f)!=(size_t)n)return 1; fclose(f);
 int *head=malloc(65536*sizeof(int));
 for(int i=0;i<65536;i++)head[i]=-1;
 int *prevpos=malloc((size_t)n*sizeof(int));
 const int INF=1<<29;
 int *dp=malloc((size_t)(n+1)*8*sizeof(int));
 int *pre=malloc((size_t)(n+1)*8*sizeof(int));
 for(size_t i=0;i<(size_t)(n+1)*8;i++){dp[i]=INF;pre[i]=-1;}
 dp[0]=0;
 unsigned char *maxlen=calloc(n,1);
 short *bestdisp=malloc((size_t)n*sizeof(short));
 for(int pos=0;pos<n;pos++){
   int ml=0,bd=0;
   if(pos+2<n){
     int cand=head[hash3(pos)],tries=0;
     while(cand>=0 && pos-cand<=0x1002 && tries<512){
       int maxl=18; if(maxl>n-pos)maxl=n-pos; if(maxl>pos-cand)maxl=pos-cand;
       if(maxl>ml){
         int l=0; while(l<maxl && data[cand+l]==data[pos+l])l++;
         if(l>ml){ml=l;bd=pos-cand-3; if(ml>=18)break;}
       }
       cand=prevpos[cand]; tries++;
     }
     prevpos[pos]=head[hash3(pos)]; head[hash3(pos)]=pos;
   }
   maxlen[pos]=ml; bestdisp[pos]=bd;
   for(int k=0;k<8;k++){
     int cur=dp[(size_t)pos*8+k]; if(cur>=INF)continue;
     int nk=(k+1)&7;
     size_t idx=(size_t)(pos+1)*8+nk;
     int c=cur+((k==0)?2:1);
     if(c<dp[idx]){dp[idx]=c;pre[idx]=(pos<<3)|k;}
     if(ml>=3){
       int mc=cur+((k==0)?3:2);
       for(int l=3;l<=ml;l++){
         size_t j=(size_t)(pos+l)*8+nk;
         if(mc<dp[j]){dp[j]=mc;pre[j]=(pos<<3)|k;}
       }
     }
   }
 }
 int bk=0; for(int k=1;k<8;k++) if(dp[(size_t)n*8+k]<dp[(size_t)n*8+bk])bk=k;
 int cap=1024,cnt=0;
 int *ipos=malloc(cap*sizeof(int)),*ilen=malloc(cap*sizeof(int));
 int pos=n,k=bk;
 while(pos>0){
   int p=pre[(size_t)pos*8+k]; if(p<0)return 1;
   if(cnt>=cap){cap*=2;ipos=realloc(ipos,cap*sizeof(int));ilen=realloc(ilen,cap*sizeof(int));}
   ipos[cnt]=p>>3; ilen[cnt]=pos-(p>>3); cnt++;
   pos=p>>3; k=p&7;
 }
 unsigned char *out=malloc((size_t)n*2);
 int olen=0,item=0,blockStart=0;
 int ignorableD=0,ignorableC=0,bestSav=0;
 for(int ii=cnt-1;ii>=0;ii--){
   if(item%8==0){blockStart=olen;out[olen++]=0;ignorableC++;}
   int p=ipos[ii],l=ilen[ii];
   if(l>=3){
     out[blockStart]|=(unsigned char)(1<<(7-(item%8)));
     out[olen++]=(unsigned char)(((l-3)<<4)|((bestdisp[p]>>8)&0xF));
     out[olen++]=(unsigned char)(bestdisp[p]&0xFF);
     ignorableD+=l; ignorableC+=2;
   }else{
     out[olen++]=data[p];
     ignorableD+=1; ignorableC+=1;
   }
   item++;
   int savings=(p+l)-olen;
   if(savings>bestSav){ignorableD=0;ignorableC=0;bestSav=savings;}
 }
 FILE*o=fopen(argv[2],"wb"); if(!o)return 1;
 fwrite(out,1,olen,o); fclose(o);
 printf("%d %d %d\n",olen,ignorableD,ignorableC);
 return 0;
}
