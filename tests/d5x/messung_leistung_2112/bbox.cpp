#include <Eigen/Geometry>
#include <chrono>
#include <cstdio>
#include <cstdlib>
#include <vector>
int main(int argc,char**argv){ size_t nv=atol(argv[1]); std::vector<Eigen::Vector3f> v(nv); for(size_t i=0;i<nv;++i) v[i]=Eigen::Vector3f(i%100,i%77,i%55);
 Eigen::Transform<double,3,Eigen::Affine> T=Eigen::Translation3d(1,2,3)*Eigen::AngleAxisd(0.3,Eigen::Vector3d::UnitZ());
 double best=1e9; Eigen::AlignedBox3d bb;
 for(int r=0;r<15;++r){ auto t0=std::chrono::steady_clock::now(); bb.setEmpty(); for(auto&p:v) bb.extend(T*p.cast<double>()); double ms=std::chrono::duration<double,std::milli>(std::chrono::steady_clock::now()-t0).count(); if(ms<best) best=ms;}
 printf("{\"vertices\":%zu,\"ms\":%.2f,\"x\":%.1f}\n",nv,best,bb.max().x()); }
