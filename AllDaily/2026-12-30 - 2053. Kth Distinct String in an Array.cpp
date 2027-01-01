// 2053. Kth Distinct String in an Array (Easy)
// https://leetcode.com/problems/kth-distinct-string-in-an-array/
// Topic: Hash Table
// Approach:
// Time:   Space:
// Paste your accepted code below.
class Solution {
public:
    string kthDistinct(vector<string>& arr, int k) {
        unordered_map<string, int> mp;

        for (string& str : arr) {
            mp[str]++;
        }

        for (string& str : arr) {

            if (mp[str] == 1) {
                k--;
            }

            if (k == 0) {
                return str;
            }
        }

        return "";
    }
};


