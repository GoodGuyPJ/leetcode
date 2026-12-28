// 3894. Traffic Signal Color (Easy)
// https://leetcode.com/problems/traffic-signal-color/
// Topic: Math
// Paste your accepted code below.
class Solution {
public:
    string trafficSignal(int timer) {
        if(timer == 0){
            return "Green";
        }else if(timer == 30){
            return "Orange";
        }else if(timer > 30 && timer <=90){
            return "Red";
        }

        return "Invalid";
    }
};
