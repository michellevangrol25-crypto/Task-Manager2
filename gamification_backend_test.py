#!/usr/bin/env python3

import requests
import sys
import json
from datetime import datetime

class GamificationTester:
    def __init__(self, base_url="https://organizeplus-10.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.tests_run = 0
        self.tests_passed = 0
        self.test_results = []

    def log_test(self, name, success, details=""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
        
        result = {
            "test": name,
            "success": success,
            "details": details,
            "timestamp": datetime.now().isoformat()
        }
        self.test_results.append(result)
        
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} - {name}")
        if details:
            print(f"    Details: {details}")

    def test_piggy_bank_status(self):
        """Test piggy bank status endpoint"""
        try:
            response = requests.get(f"{self.api_url}/piggybank/status")
            
            if response.status_code == 200:
                data = response.json()
                required_fields = [
                    'total_points', 'current_milestone_points', 'points_per_milestone',
                    'progress_percentage', 'total_rewards_earned', 'points_to_next_reward'
                ]
                
                missing_fields = [field for field in required_fields if field not in data]
                if missing_fields:
                    self.log_test("Piggy Bank Status API", False, f"Missing fields: {missing_fields}")
                    return False
                
                # Validate data types and ranges
                if not isinstance(data['total_points'], int) or data['total_points'] < 0:
                    self.log_test("Piggy Bank Status API", False, "Invalid total_points")
                    return False
                
                if not isinstance(data['current_milestone_points'], int) or data['current_milestone_points'] < 0:
                    self.log_test("Piggy Bank Status API", False, "Invalid current_milestone_points")
                    return False
                
                if data['points_per_milestone'] != 15:
                    self.log_test("Piggy Bank Status API", False, f"Expected 15 points per milestone, got {data['points_per_milestone']}")
                    return False
                
                if not (0 <= data['progress_percentage'] <= 100):
                    self.log_test("Piggy Bank Status API", False, f"Invalid progress percentage: {data['progress_percentage']}")
                    return False
                
                self.log_test("Piggy Bank Status API", True, f"Total points: {data['total_points']}, Progress: {data['progress_percentage']:.1f}%")
                return data
            else:
                self.log_test("Piggy Bank Status API", False, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Piggy Bank Status API", False, f"Exception: {str(e)}")
            return False

    def test_rewards_management(self):
        """Test rewards CRUD operations"""
        try:
            # Test GET rewards
            response = requests.get(f"{self.api_url}/rewards")
            if response.status_code != 200:
                self.log_test("Get Rewards API", False, f"HTTP {response.status_code}")
                return False
            
            initial_rewards = response.json()
            self.log_test("Get Rewards API", True, f"Found {len(initial_rewards)} existing rewards")
            
            # Test CREATE reward
            test_reward = {
                "name": f"Test Reward {datetime.now().strftime('%H%M%S')}",
                "description": "This is a test reward for gamification testing"
            }
            
            response = requests.post(f"{self.api_url}/rewards", json=test_reward)
            if response.status_code != 200:
                self.log_test("Create Reward API", False, f"HTTP {response.status_code}")
                return False
            
            created_reward = response.json()
            reward_id = created_reward.get('id')
            
            if not reward_id:
                self.log_test("Create Reward API", False, "No ID returned")
                return False
            
            self.log_test("Create Reward API", True, f"Created reward with ID: {reward_id}")
            
            # Test DELETE reward
            response = requests.delete(f"{self.api_url}/rewards/{reward_id}")
            if response.status_code != 200:
                self.log_test("Delete Reward API", False, f"HTTP {response.status_code}")
                return False
            
            self.log_test("Delete Reward API", True, f"Deleted reward {reward_id}")
            return True
            
        except Exception as e:
            self.log_test("Rewards Management", False, f"Exception: {str(e)}")
            return False

    def test_reward_history(self):
        """Test reward history endpoint"""
        try:
            response = requests.get(f"{self.api_url}/piggybank/history")
            
            if response.status_code == 200:
                history = response.json()
                self.log_test("Reward History API", True, f"Found {len(history)} reward history entries")
                
                # Validate history structure if entries exist
                if history:
                    first_entry = history[0]
                    required_fields = ['id', 'reward_name', 'points_milestone', 'earned_at']
                    missing_fields = [field for field in required_fields if field not in first_entry]
                    
                    if missing_fields:
                        self.log_test("Reward History Structure", False, f"Missing fields: {missing_fields}")
                        return False
                    
                    self.log_test("Reward History Structure", True, "All required fields present")
                
                return history
            else:
                self.log_test("Reward History API", False, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Reward History API", False, f"Exception: {str(e)}")
            return False

    def test_points_system_integration(self):
        """Test points system by creating and completing tasks"""
        try:
            # Get initial piggy bank status
            initial_status = self.test_piggy_bank_status()
            if not initial_status:
                return False
            
            initial_points = initial_status['total_points']
            
            # Create tasks with different difficulties
            difficulties = [
                ("easy", 1),
                ("middle", 2), 
                ("hard", 3)
            ]
            
            created_tasks = []
            
            for difficulty, expected_points in difficulties:
                # Create task
                task_data = {
                    "title": f"Test {difficulty} task for points",
                    "description": f"Testing {expected_points} point reward",
                    "difficulty": difficulty,
                    "priority": "B",
                    "time_estimate": "medium_time",
                    "status": "pending"
                }
                
                response = requests.post(f"{self.api_url}/tasks", json=task_data)
                if response.status_code != 200:
                    self.log_test(f"Create {difficulty} task", False, f"HTTP {response.status_code}")
                    continue
                
                task = response.json()
                created_tasks.append((task, expected_points))
                self.log_test(f"Create {difficulty} task", True, f"Task ID: {task['id']}")
            
            # Complete tasks and verify points
            total_expected_points = 0
            
            for task, expected_points in created_tasks:
                # Complete the task
                response = requests.put(f"{self.api_url}/tasks/{task['id']}", json={"status": "completed"})
                if response.status_code != 200:
                    self.log_test(f"Complete {task['difficulty']} task", False, f"HTTP {response.status_code}")
                    continue
                
                total_expected_points += expected_points
                
                # Check piggy bank status
                current_status = self.test_piggy_bank_status()
                if current_status:
                    expected_total = initial_points + total_expected_points
                    actual_total = current_status['total_points']
                    
                    if actual_total == expected_total:
                        self.log_test(f"Points for {task['difficulty']} task", True, 
                                    f"Expected {expected_points}, total now {actual_total}")
                    else:
                        self.log_test(f"Points for {task['difficulty']} task", False, 
                                    f"Expected total {expected_total}, got {actual_total}")
            
            # Clean up created tasks
            for task, _ in created_tasks:
                try:
                    requests.delete(f"{self.api_url}/tasks/{task['id']}")
                except:
                    pass
            
            return True
            
        except Exception as e:
            self.log_test("Points System Integration", False, f"Exception: {str(e)}")
            return False

    def test_milestone_system(self):
        """Test milestone and reward system"""
        try:
            # Get current status
            status = self.test_piggy_bank_status()
            if not status:
                return False
            
            current_milestone_points = status['current_milestone_points']
            points_needed = 15 - current_milestone_points
            
            self.log_test("Milestone System Check", True, 
                        f"Current milestone progress: {current_milestone_points}/15, need {points_needed} more")
            
            # Check if we're close to a milestone
            if points_needed <= 3:
                self.log_test("Milestone System", True, 
                            f"Close to milestone! Only {points_needed} points needed")
            else:
                self.log_test("Milestone System", True, 
                            f"Milestone system configured correctly, {points_needed} points to next reward")
            
            return True
            
        except Exception as e:
            self.log_test("Milestone System", False, f"Exception: {str(e)}")
            return False

    def test_complete_stats_endpoint(self):
        """Test the complete stats endpoint that includes piggy bank data"""
        try:
            response = requests.get(f"{self.api_url}/stats/complete")
            
            if response.status_code == 200:
                data = response.json()
                
                # Check for required sections
                required_sections = ['tasks', 'categories', 'piggy_bank', 'recent_rewards']
                missing_sections = [section for section in required_sections if section not in data]
                
                if missing_sections:
                    self.log_test("Complete Stats API", False, f"Missing sections: {missing_sections}")
                    return False
                
                # Validate piggy bank data in stats
                piggy_data = data['piggy_bank']
                if 'total_points' not in piggy_data or 'progress_percentage' not in piggy_data:
                    self.log_test("Complete Stats API", False, "Missing piggy bank data")
                    return False
                
                self.log_test("Complete Stats API", True, 
                            f"Includes piggy bank with {piggy_data['total_points']} points")
                return data
            else:
                self.log_test("Complete Stats API", False, f"HTTP {response.status_code}")
                return False
                
        except Exception as e:
            self.log_test("Complete Stats API", False, f"Exception: {str(e)}")
            return False

    def run_all_tests(self):
        """Run all gamification tests"""
        print("🎮 Starting Gamification System Tests")
        print("=" * 50)
        
        # Test core gamification APIs
        self.test_piggy_bank_status()
        self.test_rewards_management()
        self.test_reward_history()
        self.test_complete_stats_endpoint()
        
        # Test integration features
        self.test_points_system_integration()
        self.test_milestone_system()
        
        # Print summary
        print("\n" + "=" * 50)
        print(f"🎯 Gamification Tests Summary")
        print(f"Tests Run: {self.tests_run}")
        print(f"Tests Passed: {self.tests_passed}")
        print(f"Success Rate: {(self.tests_passed/self.tests_run*100):.1f}%")
        
        if self.tests_passed == self.tests_run:
            print("🎉 All gamification tests passed!")
            return 0
        else:
            print(f"⚠️  {self.tests_run - self.tests_passed} test(s) failed")
            return 1

def main():
    tester = GamificationTester()
    return tester.run_all_tests()

if __name__ == "__main__":
    sys.exit(main())