#include <vector>
#include <functional>
#include <algorithm>
#include <limits>
#include <optional>
#include <random>
#include <iostream>
#include <set>
#include <utility>
static void d5x_minimize_tool_changes(std::vector<std::vector<unsigned int>>&          sequences,
                                      const std::function<bool(size_t, unsigned int)>& can_start,
                                      const std::function<bool(size_t, unsigned int)>& can_end)
{
    unsigned int filaments = 0;
    for (const auto &seq : sequences)
        for (unsigned int f : seq)
            filaments = std::max(filaments, f + 1);

    // Possible (first, last) pairs of a layer; Orca's own comes first, so it wins a tie.
    auto orders = [&](size_t layer) {
        const auto                                       &seq = sequences[layer];
        const std::pair<unsigned int, unsigned int>       own(seq.front(), seq.back());
        std::vector<std::pair<unsigned int, unsigned int>> out;
        for (unsigned int first : seq)
            for (unsigned int last : seq)
                if ((first != last || seq.size() == 1) && can_start(layer, first) && can_end(layer, last))
                    out.emplace_back(first, last);
        std::stable_partition(out.begin(), out.end(), [&own](const auto &order) { return order == own; });
        if (out.empty())
            out.push_back(own);
        return out;
    };

    // after[layer][tool]: fewest changes at the seams from this layer on, when `tool` was the last one before it.
    std::vector<std::vector<int>> after(sequences.size() + 1, std::vector<int>(filaments, 0));
    for (size_t layer = sequences.size(); layer-- > 0;) {
        if (sequences[layer].empty()) {
            after[layer] = after[layer + 1];
            continue;
        }
        std::fill(after[layer].begin(), after[layer].end(), std::numeric_limits<int>::max());
        for (const auto &[first, last] : orders(layer))
            for (unsigned int prev = 0; prev < filaments; ++prev)
                after[layer][prev] = std::min(after[layer][prev], int(prev != first) + after[layer + 1][last]);
    }

    std::optional<unsigned int> prev;
    for (size_t layer = 0; layer < sequences.size(); ++layer) {
        auto &seq = sequences[layer];
        if (seq.empty())
            continue;
        int                                   fewest = std::numeric_limits<int>::max();
        std::pair<unsigned int, unsigned int> best;
        for (const auto &order : orders(layer))
            if (const int changes = int(prev && *prev != order.first) + after[layer + 1][order.second]; changes < fewest) {
                fewest = changes;
                best   = order;
            }
        std::stable_partition(seq.begin(), seq.end(), [&best](unsigned int f) { return f == best.first; });
        if (seq.size() > 1)
            std::stable_partition(seq.begin(), seq.end(), [&best](unsigned int f) { return f != best.second; });
        prev = seq.back();
    }
}

using Seqs=std::vector<std::vector<unsigned>>;
static int changes(const Seqs&s){int c=0,p=-1;for(auto&l:s)for(unsigned t:l){if(p>=0&&p!=int(t))++c;p=t;}return c;}
static int brute(Seqs s,size_t i,int prev,const std::function<bool(size_t,const std::vector<unsigned>&)>&ok){ if(i==s.size())return 0; if(s[i].empty())return brute(s,i+1,prev,ok);
  auto v=s[i];std::sort(v.begin(),v.end());int best=1<<20;do{ if(!ok(i,v))continue; int c=0,p=prev;for(unsigned t:v){if(p>=0&&p!=int(t))++c;p=t;} if(c>=best)continue; best=std::min(best,c+brute(s,i+1,p,ok));}while(std::next_permutation(v.begin(),v.end()));return best;}
int main(){ std::mt19937 r(7); int n=0,bad=0,kept=0;
 for(int k=0;k<6000;++k){ int L=1+r()%5,T=1+r()%4; Seqs s(L); std::vector<std::pair<int,int>> con(L,{-1,-1}); std::vector<char> fix(L,0);
  for(int i=0;i<L;++i){ for(int t=0;t<T;++t)if(r()%3)s[i].push_back(t+(t>1?2:0)); std::shuffle(s[i].begin(),s[i].end(),r);
    if(k%3==1&&s[i].size()>1){con[i]={int(s[i][0]),int(s[i][1])};} if(k%3==2)fix[i]=r()%4==0; }
  auto orig=s;
  auto okfull=[&](size_t i,const std::vector<unsigned>&v){ if(fix[i])return v==orig[i]; if(con[i].first<0)return true; return std::find(v.begin(),v.end(),unsigned(con[i].first))<std::find(v.begin(),v.end(),unsigned(con[i].second)); };
  d5x_minimize_tool_changes(s,[&](size_t i,unsigned f){return fix[i]?f==orig[i].front():int(f)!=con[i].second;},[&](size_t i,unsigned f){return fix[i]?f==orig[i].back():int(f)!=con[i].first;});
  int b=brute(orig,0,-1,okfull); bool same=true; for(int i=0;i<L;++i){auto a=orig[i],c=s[i];std::sort(a.begin(),a.end());std::sort(c.begin(),c.end());same&=a==c; same&=(!fix[i]||s[i]==orig[i]);}
  ++n; if(changes(s)!=b||!same){++bad; if(bad<4)std::cout<<"falsch "<<changes(s)<<" statt "<<b<<"\n";} if(changes(orig)==b){ kept+= s==orig; if(s!=orig&&okfull(0,orig[0])){} }
 } std::cout<<n<<" Faelle, "<<bad<<" falsch, unveraendert gelassen "<<kept<<"\n"; return bad!=0; }