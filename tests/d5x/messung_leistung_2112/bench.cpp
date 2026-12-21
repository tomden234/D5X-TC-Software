// Messung: was die Detailerkennung je Modell rechnet (Relief + Zweck-Segmentierung), synthetische Kugeln.
#include "d5x/toolheads/Relief.hpp"
#include "d5x/toolheads/Segmentation.hpp"
#include <sys/resource.h>
#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <map>
using namespace Slic3r; using namespace Slic3r::D5X::Toolheads;
static long rss_kb(){ FILE*f=fopen("/proc/self/status","r"); char l[256]; long v=0; while(fgets(l,256,f)) if(!strncmp(l,"VmRSS:",6)) v=atol(l+6); fclose(f); return v;}
static long peak_kb(){ FILE*f=fopen("/proc/self/status","r"); char l[256]; long v=0; while(fgets(l,256,f)) if(!strncmp(l,"VmHWM:",6)) v=atol(l+6); fclose(f); return v;}
indexed_triangle_set sphere(int n){ // UV-Kugel mit Wellen, 2*n*n Dreiecke, r 20 mm
  indexed_triangle_set m;
  for(int i=0;i<=n;++i) for(int j=0;j<n;++j){ double th=M_PI*i/n, ph=2*M_PI*j/n; double r=20+0.4*std::sin(7*th)*std::cos(9*ph);
    m.vertices.emplace_back(float(r*std::sin(th)*std::cos(ph)),float(r*std::sin(th)*std::sin(ph)),float(20+r*std::cos(th)));}
  for(int i=0;i<n;++i) for(int j=0;j<n;++j){ int a=i*n+j,b=i*n+(j+1)%n,c=(i+1)*n+j,d=(i+1)*n+(j+1)%n;
    m.indices.emplace_back(a,c,b); m.indices.emplace_back(b,c,d);}
  return m;}
int main(int argc,char**argv){
  int n=atoi(argv[1]); const char* what=argv[2];
  indexed_triangle_set m=sphere(n); long base=rss_kb();
  auto tc=std::chrono::steady_clock::now();
  { indexed_triangle_set c=m; Eigen::Matrix3f R=Eigen::AngleAxisf(0.3f,Eigen::Vector3f::UnitZ()).toRotationMatrix(); for(auto&p:c.vertices) p=R*p+Eigen::Vector3f(1,2,3); if(c.vertices.empty()) return 1; }
  double copy_ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-tc).count();
  auto t0=std::chrono::steady_clock::now();
  size_t res=0;
  if(!strcmp(what,"relief")||!strcmp(what,"beide")){ indexed_triangle_set copy=m; auto f=find_reliefs_all(copy); res+=f.size(); }
  auto t1=std::chrono::steady_clock::now();
  if(!strcmp(what,"seg")||!strcmp(what,"beide")){ indexed_triangle_set copy=m; auto s=segment(copy); res+=s.purpose.size(); }
  auto t2=std::chrono::steady_clock::now();
  printf("{\"kopie_ui_ms\":%.1f,\"dreiecke\":%zu,\"relief_ms\":%.0f,\"seg_ms\":%.0f,\"rss_modell_mb\":%.1f,\"peak_mb\":%.1f,\"zusatz_mb\":%.1f,\"r\":%zu}\n", copy_ms, m.indices.size(),
    std::chrono::duration<double,std::milli>(t1-t0).count(), std::chrono::duration<double,std::milli>(t2-t1).count(), base/1024., peak_kb()/1024., (peak_kb()-base)/1024., res);
}
