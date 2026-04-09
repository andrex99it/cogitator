#!/usr/bin/env python3
"""
FiveM Server Monitor Backend API Testing
Tests all endpoints for the Warhammer 40k styled FiveM monitoring application
"""

import requests
import sys
import json
from datetime import datetime
import time

class FiveMAPITester:
    def __init__(self, base_url="https://grimdark-fivem.preview.emergentagent.com"):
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
            print(f"✅ {name} - PASSED")
        else:
            print(f"❌ {name} - FAILED: {details}")
        
        self.test_results.append({
            "test": name,
            "success": success,
            "details": details,
            "timestamp": datetime.now().isoformat()
        })

    def run_test(self, name, method, endpoint, expected_status, data=None, timeout=10):
        """Run a single API test"""
        url = f"{self.api_url}/{endpoint}" if endpoint else self.api_url
        headers = {'Content-Type': 'application/json'}
        
        print(f"\n🔍 Testing {name}...")
        print(f"   URL: {url}")
        
        try:
            if method == 'GET':
                response = requests.get(url, headers=headers, timeout=timeout)
            elif method == 'POST':
                response = requests.post(url, json=data, headers=headers, timeout=timeout)
            elif method == 'DELETE':
                response = requests.delete(url, headers=headers, timeout=timeout)
            else:
                self.log_test(name, False, f"Unsupported method: {method}")
                return False, {}

            success = response.status_code == expected_status
            response_data = {}
            
            try:
                response_data = response.json()
            except:
                response_data = {"raw_response": response.text}

            if success:
                self.log_test(name, True, f"Status: {response.status_code}")
                print(f"   Response: {json.dumps(response_data, indent=2)[:200]}...")
            else:
                self.log_test(name, False, f"Expected {expected_status}, got {response.status_code}. Response: {response.text[:200]}")

            return success, response_data

        except requests.exceptions.Timeout:
            self.log_test(name, False, "Request timeout")
            return False, {}
        except requests.exceptions.ConnectionError:
            self.log_test(name, False, "Connection error - server may be down")
            return False, {}
        except Exception as e:
            self.log_test(name, False, f"Exception: {str(e)}")
            return False, {}

    def test_root_endpoint(self):
        """Test API root endpoint"""
        return self.run_test("API Root", "GET", "", 200)

    def test_system_status(self):
        """Test system status endpoint"""
        success, data = self.run_test("System Status", "GET", "system/status", 200)
        if success:
            required_fields = ["status", "servers_monitored", "total_snapshots", "update_interval"]
            for field in required_fields:
                if field not in data:
                    self.log_test("System Status Fields", False, f"Missing field: {field}")
                    return False
            self.log_test("System Status Fields", True, "All required fields present")
        return success

    def test_get_servers_empty(self):
        """Test getting servers list (may be empty initially)"""
        return self.run_test("Get Servers List", "GET", "servers", 200)

    def test_add_server(self, server_id="test123"):
        """Test adding a server"""
        data = {"server_id": server_id}
        success, response = self.run_test("Add Server", "POST", "servers", 200, data)
        
        if success:
            required_fields = ["id", "server_id", "status", "last_updated", "created_at"]
            for field in required_fields:
                if field not in response:
                    self.log_test("Add Server Response Fields", False, f"Missing field: {field}")
                    return False, None
            self.log_test("Add Server Response Fields", True, "All required fields present")
            return True, response.get("server_id")
        return False, None

    def test_add_duplicate_server(self, server_id="test123"):
        """Test adding duplicate server (should fail)"""
        data = {"server_id": server_id}
        return self.run_test("Add Duplicate Server", "POST", "servers", 400, data)

    def test_get_servers_with_data(self):
        """Test getting servers list after adding servers"""
        success, data = self.run_test("Get Servers With Data", "GET", "servers", 200)
        if success and isinstance(data, list) and len(data) > 0:
            server = data[0]
            required_fields = ["id", "server_id", "status", "last_updated", "created_at"]
            for field in required_fields:
                if field not in server:
                    self.log_test("Server Data Fields", False, f"Missing field: {field}")
                    return False
            self.log_test("Server Data Fields", True, "All required fields present")
        return success

    def test_get_server_history(self, server_id="test123"):
        """Test getting server history"""
        return self.run_test("Get Server History", "GET", f"servers/{server_id}/history", 200)

    def test_refresh_server(self, server_id="test123"):
        """Test refreshing a single server"""
        return self.run_test("Refresh Single Server", "POST", f"servers/{server_id}/refresh", 200)

    def test_refresh_all_servers(self):
        """Test refreshing all servers"""
        return self.run_test("Refresh All Servers", "POST", "servers/refresh-all", 200)

    def test_delete_server(self, server_id="test123"):
        """Test deleting a server"""
        return self.run_test("Delete Server", "DELETE", f"servers/{server_id}", 200)

    def test_delete_nonexistent_server(self):
        """Test deleting non-existent server"""
        return self.run_test("Delete Non-existent Server", "DELETE", "servers/nonexistent123", 404)

    def test_get_history_nonexistent_server(self):
        """Test getting history for non-existent server"""
        return self.run_test("Get History Non-existent Server", "GET", "servers/nonexistent123/history", 200)

    def run_all_tests(self):
        """Run all backend tests"""
        print("=" * 60)
        print("🚀 STARTING FIVEM MONITOR BACKEND API TESTS")
        print("=" * 60)
        
        # Test basic endpoints
        self.test_root_endpoint()
        self.test_system_status()
        self.test_get_servers_empty()
        
        # Test server management
        success, server_id = self.test_add_server("test123")
        if success:
            self.test_add_duplicate_server("test123")
            self.test_get_servers_with_data()
            self.test_get_server_history("test123")
            self.test_refresh_server("test123")
            
            # Wait a moment for refresh to complete
            time.sleep(2)
            
            self.test_refresh_all_servers()
            
            # Test with another server
            self.test_add_server("test456")
            
            # Clean up
            self.test_delete_server("test123")
            self.test_delete_server("test456")
        
        # Test error cases
        self.test_delete_nonexistent_server()
        self.test_get_history_nonexistent_server()
        
        # Print summary
        print("\n" + "=" * 60)
        print("📊 TEST SUMMARY")
        print("=" * 60)
        print(f"Total Tests: {self.tests_run}")
        print(f"Passed: {self.tests_passed}")
        print(f"Failed: {self.tests_run - self.tests_passed}")
        print(f"Success Rate: {(self.tests_passed/self.tests_run)*100:.1f}%")
        
        if self.tests_passed == self.tests_run:
            print("🎉 ALL TESTS PASSED!")
            return 0
        else:
            print("⚠️  SOME TESTS FAILED!")
            return 1

def main():
    """Main test runner"""
    tester = FiveMAPITester()
    return tester.run_all_tests()

if __name__ == "__main__":
    sys.exit(main())