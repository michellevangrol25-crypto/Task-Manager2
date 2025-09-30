#!/usr/bin/env python3
"""
Real-time Synchronization and Smart Recurring Task Management Backend Test
Tests WebSocket connections, real-time task operations, and recurring task intelligence
"""

import requests
import asyncio
import websockets
import json
import sys
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import uuid
import time

class RealtimeBackendTester:
    def __init__(self, base_url="https://organizeplus-10.preview.emergentagent.com"):
        self.base_url = base_url
        self.api_url = f"{base_url}/api"
        self.ws_url = base_url.replace('https://', 'wss://').replace('http://', 'ws://') + '/ws'
        self.tests_run = 0
        self.tests_passed = 0
        self.websocket_messages = []
        self.test_tasks = []

    def log_test(self, name: str, success: bool, details: str = ""):
        """Log test result"""
        self.tests_run += 1
        if success:
            self.tests_passed += 1
            print(f"✅ {name} - PASSED {details}")
        else:
            print(f"❌ {name} - FAILED {details}")
        return success

    def run_api_test(self, name: str, method: str, endpoint: str, expected_status: int, data: dict = None) -> tuple:
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}"
        headers = {'Content-Type': 'application/json'}
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=10)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=10)
            elif method == 'PUT':
                response = requests.put(url, json=data, headers=headers, timeout=10)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=10)
            
            success = response.status_code == expected_status
            
            # Try to parse JSON response
            try:
                result_data = response.json()
            except:
                result_data = {"raw_response": response.text}
            
            details = f"Status: {response.status_code}"
            if not success:
                details += f", Expected: {expected_status}"
                if response.text:
                    details += f", Response: {response.text[:100]}"
            
            self.log_test(name, success, details)
            return success, result_data
            
        except Exception as e:
            self.log_test(name, False, f"Error: {str(e)}")
            return False, {}

    async def test_websocket_connection(self):
        """Test WebSocket connection establishment"""
        try:
            print(f"\n🔌 Testing WebSocket Connection to {self.ws_url}")
            
            # Connect with timeout
            websocket = await asyncio.wait_for(websockets.connect(self.ws_url), timeout=10)
            
            try:
                # Send a test message
                await websocket.send("test connection")
                
                # Wait briefly for any response
                try:
                    response = await asyncio.wait_for(websocket.recv(), timeout=2)
                    print(f"📨 WebSocket response received: {response[:100]}...")
                except asyncio.TimeoutError:
                    print("📨 No immediate response (expected for this endpoint)")
                
                self.log_test("WebSocket Connection", True, f"Connected to {self.ws_url}")
                return True
                
            finally:
                await websocket.close()
                
        except Exception as e:
            self.log_test("WebSocket Connection", False, f"Error: {str(e)}")
            return False

    async def test_websocket_real_time_updates(self):
        """Test real-time task updates via WebSocket"""
        try:
            print(f"\n📡 Testing Real-time Task Updates via WebSocket")
            
            # Connect to WebSocket
            websocket = await asyncio.wait_for(websockets.connect(self.ws_url), timeout=10)
            
            try:
                print("🔗 WebSocket connected for real-time testing")
                
                # Create a task via API and listen for WebSocket broadcast
                task_data = {
                    "title": f"Real-time Test Task {datetime.now().strftime('%H:%M:%S')}",
                    "description": "Testing real-time synchronization",
                    "difficulty": "middle",
                    "priority": "B",
                    "time_estimate": "medium_time",
                    "status": "pending"
                }
                
                # Start listening for WebSocket messages
                websocket_task = asyncio.create_task(self.listen_for_websocket_messages(websocket, 5))
                
                # Wait a moment then create task
                await asyncio.sleep(1)
                success, task = self.run_api_test(
                    "Create Task for Real-time Test",
                    "POST", "tasks", 200, task_data
                )
                
                if success:
                    self.test_tasks.append(task['id'])
                    
                    # Wait for WebSocket messages
                    messages = await websocket_task
                    
                    # Check if we received task creation broadcast
                    task_created_broadcast = any(
                        msg.get('type') == 'task_update' and 
                        msg.get('action') == 'created' and
                        msg.get('task', {}).get('id') == task['id']
                        for msg in messages
                    )
                    
                    self.log_test("Real-time Task Creation Broadcast", task_created_broadcast, 
                                f"Received {len(messages)} WebSocket messages")
                    
                    # Test task update broadcast
                    if task_created_broadcast:
                        # Update task status and listen for broadcast
                        websocket_task2 = asyncio.create_task(self.listen_for_websocket_messages(websocket, 3))
                        
                        await asyncio.sleep(0.5)
                        update_success, _ = self.run_api_test(
                            "Update Task for Real-time Test",
                            "PUT", f"tasks/{task['id']}", 200, {"status": "completed"}
                        )
                        
                        if update_success:
                            update_messages = await websocket_task2
                            
                            task_updated_broadcast = any(
                                msg.get('type') == 'task_update' and 
                                msg.get('action') == 'updated' and
                                msg.get('task', {}).get('id') == task['id']
                                for msg in update_messages
                            )
                            
                            # Check for points awarded in broadcast
                            points_broadcast = any(
                                msg.get('points_awarded') is not None
                                for msg in update_messages
                            )
                            
                            self.log_test("Real-time Task Update Broadcast", task_updated_broadcast,
                                        f"Received {len(update_messages)} messages")
                            self.log_test("Real-time Points Notification", points_broadcast,
                                        "Points awarded broadcast included")
                    
                    return task_created_broadcast
                else:
                    return False
                    
            finally:
                await websocket.close()
                    
        except Exception as e:
            self.log_test("Real-time WebSocket Updates", False, f"Error: {str(e)}")
            return False

    async def listen_for_websocket_messages(self, websocket, timeout_seconds: int) -> List[Dict]:
        """Listen for WebSocket messages for a specified time"""
        messages = []
        end_time = time.time() + timeout_seconds
        
        try:
            while time.time() < end_time:
                try:
                    message = await asyncio.wait_for(websocket.recv(), timeout=1)
                    parsed_message = json.loads(message)
                    messages.append(parsed_message)
                    print(f"📨 WebSocket message: {parsed_message.get('type', 'unknown')} - {parsed_message.get('action', 'no action')}")
                except asyncio.TimeoutError:
                    continue
                except json.JSONDecodeError:
                    print(f"📨 Non-JSON WebSocket message: {message}")
                    continue
        except Exception as e:
            print(f"⚠️ WebSocket listening error: {e}")
        
        return messages

    def test_recurring_task_creation(self):
        """Test creating recurring tasks"""
        print(f"\n🔄 Testing Recurring Task Creation")
        
        # Create a daily recurring task
        recurring_task_data = {
            "title": f"Daily Recurring Task {datetime.now().strftime('%H:%M:%S')}",
            "description": "Testing recurring task functionality",
            "difficulty": "easy",
            "priority": "B",
            "time_estimate": "short_time",
            "status": "pending",
            "due_date": (datetime.utcnow() + timedelta(hours=1)).isoformat(),
            "recurrence": "daily",
            "recurrence_end_date": (datetime.utcnow() + timedelta(days=7)).isoformat()
        }
        
        success, task = self.run_api_test(
            "Create Daily Recurring Task",
            "POST", "tasks", 201, recurring_task_data
        )
        
        if success:
            self.test_tasks.append(task['id'])
            
            # Verify recurring task properties
            has_recurrence = task.get('recurrence') == 'daily'
            has_next_due_date = task.get('next_due_date') is not None
            is_not_instance = not task.get('is_recurring_instance', False)
            
            self.log_test("Recurring Task Properties", 
                         has_recurrence and has_next_due_date and is_not_instance,
                         f"Recurrence: {task.get('recurrence')}, Next due: {task.get('next_due_date')}")
            
            return task
        
        return None

    def test_recurring_task_endpoints(self):
        """Test recurring task specific endpoints"""
        print(f"\n📋 Testing Recurring Task Endpoints")
        
        # First, let's get all tasks to see what we have
        success, all_tasks = self.run_api_test(
            "Get All Tasks (for debugging)",
            "GET", "tasks?limit=100", 200
        )
        
        if success:
            recurring_tasks_found = [task for task in all_tasks if task.get('recurrence') != 'none']
            print(f"🔍 Found {len(recurring_tasks_found)} recurring tasks in all tasks")
            
            # Now test the recurring tasks endpoint
            success, recurring_tasks = self.run_api_test(
                "Get Recurring Tasks",
                "GET", "tasks/recurring", 200
            )
            
            if success:
                recurring_count = len(recurring_tasks)
                self.log_test("Recurring Tasks List", True, f"Found {recurring_count} recurring tasks")
                
                # Test recurring task instances endpoint if we have recurring tasks
                if recurring_count > 0:
                    parent_id = recurring_tasks[0]['id']
                    success, instances = self.run_api_test(
                        "Get Recurring Task Instances",
                        "GET", f"tasks/recurring/{parent_id}/instances", 200
                    )
                    
                    if success:
                        self.log_test("Recurring Task Instances", True, f"Found {len(instances)} instances")
                        return instances
                else:
                    print("⚠️ No recurring tasks found to test instances endpoint")
            else:
                # If the endpoint fails, it might be a server issue
                print("⚠️ Recurring tasks endpoint failed - this might be a server implementation issue")
        
        return []

    def test_smart_recurring_task_deletion(self):
        """Test smart recurring task deletion behavior"""
        print(f"\n🧠 Testing Smart Recurring Task Deletion")
        
        # Create a recurring task for deletion testing
        recurring_task = self.test_recurring_task_creation()
        
        if recurring_task:
            task_id = recurring_task['id']
            
            # Test deleting main recurring task (should cancel, not delete)
            success, delete_response = self.run_api_test(
                "Delete Main Recurring Task (Should Cancel)",
                "DELETE", f"tasks/{task_id}", 200
            )
            
            if success:
                action = delete_response.get('action')
                message = delete_response.get('message', '')
                task_type = delete_response.get('task_type')
                
                is_cancelled = action == 'cancelled'
                is_recurring_type = task_type == 'recurring'
                has_cancel_message = 'cancelled' in message.lower()
                
                self.log_test("Smart Recurring Task Cancellation", 
                             is_cancelled and is_recurring_type and has_cancel_message,
                             f"Action: {action}, Type: {task_type}")
                
                # Verify task is cancelled, not deleted
                success, cancelled_task = self.run_api_test(
                    "Verify Task Cancelled (Not Deleted)",
                    "GET", f"tasks/{task_id}", 200
                )
                
                if success:
                    is_cancelled_status = cancelled_task.get('status') == 'cancelled'
                    self.log_test("Task Status After Deletion", is_cancelled_status,
                                 f"Status: {cancelled_task.get('status')}")
                
                return True
        
        return False

    def test_recurring_task_instance_deletion(self):
        """Test recurring task instance deletion"""
        print(f"\n📅 Testing Recurring Task Instance Deletion")
        
        # Create a recurring task and manually generate next instance
        recurring_task = self.test_recurring_task_creation()
        
        if recurring_task:
            task_id = recurring_task['id']
            
            # Manually generate next instance
            success, generation_response = self.run_api_test(
                "Generate Next Recurring Instance",
                "POST", f"tasks/recurring/{task_id}/generate-next", 200
            )
            
            if success:
                next_task = generation_response.get('next_task')
                if next_task:
                    instance_id = next_task['id']
                    self.test_tasks.append(instance_id)
                    
                    # Verify it's an instance
                    is_instance = next_task.get('is_recurring_instance', False)
                    has_parent = next_task.get('parent_task_id') == task_id
                    
                    self.log_test("Recurring Instance Generation", 
                                 is_instance and has_parent,
                                 f"Instance ID: {instance_id}")
                    
                    # Now delete the instance (should actually delete, not cancel)
                    success, delete_response = self.run_api_test(
                        "Delete Recurring Task Instance",
                        "DELETE", f"tasks/{instance_id}", 200
                    )
                    
                    if success:
                        action = delete_response.get('action')
                        is_deleted = action == 'deleted'
                        
                        self.log_test("Recurring Instance Deletion", is_deleted,
                                     f"Action: {action}")
                        
                        # Verify instance is actually deleted
                        success, _ = self.run_api_test(
                            "Verify Instance Deleted",
                            "GET", f"tasks/{instance_id}", 404
                        )
                        
                        return success
        
        return False

    def test_background_task_scheduler(self):
        """Test background task scheduler functionality"""
        print(f"\n⏰ Testing Background Task Scheduler")
        
        # Create a recurring task with due date in the past to trigger generation
        past_due_task_data = {
            "title": f"Past Due Recurring Task {datetime.now().strftime('%H:%M:%S')}",
            "description": "Testing background scheduler",
            "difficulty": "easy",
            "priority": "C",
            "time_estimate": "short_time",
            "status": "pending",
            "due_date": (datetime.utcnow() - timedelta(minutes=10)).isoformat(),
            "recurrence": "daily",
            "next_due_date": (datetime.utcnow() - timedelta(minutes=5)).isoformat()
        }
        
        success, task = self.run_api_test(
            "Create Past Due Recurring Task",
            "POST", "tasks", 201, past_due_task_data
        )
        
        if success:
            self.test_tasks.append(task['id'])
            
            # Wait a moment for background scheduler to potentially run
            print("⏳ Waiting for background scheduler (5 seconds)...")
            time.sleep(5)
            
            # Check if new instances were generated
            success, instances = self.run_api_test(
                "Check Generated Instances",
                "GET", f"tasks/recurring/{task['id']}/instances", 200
            )
            
            if success:
                instance_count = len(instances)
                has_instances = instance_count > 1  # Original + generated
                
                self.log_test("Background Task Generation", has_instances,
                             f"Found {instance_count} total instances")
                
                return has_instances
        
        return False

    def test_realtime_status_endpoint(self):
        """Test real-time status endpoint"""
        print(f"\n📊 Testing Real-time Status Endpoint")
        
        success, status = self.run_api_test(
            "Real-time Status Endpoint",
            "GET", "realtime/status", 200
        )
        
        if success:
            has_connections = 'websocket_connections' in status
            is_enabled = status.get('realtime_enabled', False)
            has_features = len(status.get('features', [])) > 0
            
            self.log_test("Real-time Status Data", 
                         has_connections and is_enabled and has_features,
                         f"Connections: {status.get('websocket_connections', 0)}, Features: {len(status.get('features', []))}")
            
            return True
        
        return False

    async def test_websocket_reconnection(self):
        """Test WebSocket reconnection behavior"""
        print(f"\n🔄 Testing WebSocket Reconnection")
        
        try:
            # Connect and disconnect multiple times
            for i in range(3):
                websocket = await asyncio.wait_for(websockets.connect(self.ws_url), timeout=5)
                try:
                    await websocket.send(f"test connection {i+1}")
                    print(f"🔗 Connection {i+1} established")
                    await asyncio.sleep(1)
                finally:
                    await websocket.close()
                    print(f"🔌 Connection {i+1} closed")
                    await asyncio.sleep(0.5)
            
            self.log_test("WebSocket Reconnection", True, "Multiple connections successful")
            return True
            
        except Exception as e:
            self.log_test("WebSocket Reconnection", False, f"Error: {str(e)}")
            return False

    def cleanup_test_tasks(self):
        """Clean up test tasks"""
        print(f"\n🧹 Cleaning up {len(self.test_tasks)} test tasks...")
        
        for task_id in self.test_tasks:
            try:
                response = requests.delete(f"{self.api_url}/tasks/{task_id}", timeout=5)
                if response.status_code in [200, 404]:
                    print(f"✅ Cleaned up task {task_id}")
                else:
                    print(f"⚠️ Could not clean up task {task_id}: {response.status_code}")
            except Exception as e:
                print(f"⚠️ Error cleaning up task {task_id}: {e}")

    async def run_all_tests(self):
        """Run all real-time and recurring task tests"""
        print("🚀 Starting Real-time Synchronization and Smart Recurring Task Management Tests")
        print(f"🌐 Backend URL: {self.base_url}")
        print(f"🔌 WebSocket URL: {self.ws_url}")
        print("=" * 80)
        
        try:
            # Test WebSocket connection
            await self.test_websocket_connection()
            
            # Test real-time updates
            await self.test_websocket_real_time_updates()
            
            # Test WebSocket reconnection
            await self.test_websocket_reconnection()
            
            # Test real-time status endpoint
            self.test_realtime_status_endpoint()
            
            # Test recurring task creation
            self.test_recurring_task_creation()
            
            # Test recurring task endpoints
            self.test_recurring_task_endpoints()
            
            # Test smart recurring task deletion
            self.test_smart_recurring_task_deletion()
            
            # Test recurring task instance deletion
            self.test_recurring_task_instance_deletion()
            
            # Test background task scheduler
            self.test_background_task_scheduler()
            
        finally:
            # Clean up test tasks
            self.cleanup_test_tasks()
        
        # Print final results
        print("\n" + "=" * 80)
        print(f"📊 REAL-TIME & RECURRING TASK TESTS COMPLETED")
        print(f"✅ Tests Passed: {self.tests_passed}/{self.tests_run}")
        print(f"📈 Success Rate: {(self.tests_passed/self.tests_run)*100:.1f}%")
        
        if self.tests_passed == self.tests_run:
            print("🎉 ALL TESTS PASSED!")
            return 0
        else:
            print(f"⚠️ {self.tests_run - self.tests_passed} tests failed")
            return 1

async def main():
    """Main test runner"""
    tester = RealtimeBackendTester()
    return await tester.run_all_tests()

if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\n⏹️ Tests interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n💥 Test runner error: {e}")
        sys.exit(1)