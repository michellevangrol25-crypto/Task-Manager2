import React, { useState, useEffect } from "react";
import "./App.css";
import axios from "axios";
import { Button } from "./components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "./components/ui/card";
import { Input } from "./components/ui/input";
import { Label } from "./components/ui/label";
import { Textarea } from "./components/ui/textarea";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "./components/ui/select";
import { Badge } from "./components/ui/badge";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle, DialogTrigger } from "./components/ui/dialog";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "./components/ui/tabs";
import { Calendar, Plus, Filter, Search, BarChart3, CheckCircle, Clock, AlertCircle } from "lucide-react";
import { toast } from "sonner";
import { Toaster } from "./components/ui/sonner";

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;
const WS_URL = BACKEND_URL.replace('https://', 'wss://').replace('http://', 'ws://') + '/ws';

// Calendar Setup Dialog Component
function CalendarSetupDialog() {
  const [isOpen, setIsOpen] = useState(false);
  const [calendarStatus, setCalendarStatus] = useState({ enabled: false, configured: false, authenticated: false });
  const [setupData, setSetupData] = useState({ client_id: "", client_secret: "" });
  const [isLoading, setIsLoading] = useState(false);

  // Check calendar status
  const checkCalendarStatus = async () => {
    try {
      const response = await axios.get(`${API}/calendar/status`);
      setCalendarStatus(response.data);
    } catch (error) {
      console.error("Error checking calendar status:", error);
    }
  };

  // Setup Google Calendar integration
  const setupCalendar = async () => {
    if (!setupData.client_id || !setupData.client_secret) {
      toast.error("Please provide both Client ID and Client Secret");
      return;
    }

    setIsLoading(true);
    try {
      const response = await axios.post(`${API}/calendar/setup`, {
        client_id: setupData.client_id,
        client_secret: setupData.client_secret,
        redirect_uri: `${BACKEND_URL}/api/auth/callback`
      });

      toast.success("Calendar configuration saved! Click the auth URL to complete setup.");
      
      if (response.data.auth_url) {
        window.open(response.data.auth_url, '_blank');
      }
      
      await checkCalendarStatus();
      
    } catch (error) {
      console.error("Calendar setup error:", error);
      toast.error("Failed to setup calendar integration");
    } finally {
      setIsLoading(false);
    }
  };

  // Disconnect calendar
  const disconnectCalendar = async () => {
    try {
      await axios.delete(`${API}/calendar/disconnect`);
      toast.success("Calendar disconnected successfully");
      setCalendarStatus({ enabled: false, configured: false, authenticated: false });
    } catch (error) {
      console.error("Disconnect error:", error);
      toast.error("Failed to disconnect calendar");
    }
  };

  // Sync with calendar
  const syncCalendar = async () => {
    try {
      const response = await axios.post(`${API}/calendar/sync`);
      toast.success(`Calendar sync completed! Processed ${response.data.tasks_processed} tasks`);
    } catch (error) {
      console.error("Sync error:", error);
      toast.error("Failed to sync with calendar");
    }
  };

  useEffect(() => {
    if (isOpen) {
      checkCalendarStatus();
    }
  }, [isOpen]);

  const getStatusBadge = () => {
    if (calendarStatus.authenticated) {
      return <Badge className="bg-green-100 text-green-800">Connected</Badge>;
    } else if (calendarStatus.configured) {
      return <Badge className="bg-yellow-100 text-yellow-800">Configured</Badge>;
    } else {
      return <Badge className="bg-gray-100 text-gray-800">Not Connected</Badge>;
    }
  };

  return (
    <Dialog open={isOpen} onOpenChange={setIsOpen}>
      <DialogTrigger asChild>
        <Button 
          variant="outline" 
          size="sm"
          className="flex items-center gap-2"
        >
          <Calendar className="h-4 w-4" />
          {calendarStatus.configured ? "Calendar Settings" : "Connect Calendar"}
        </Button>
      </DialogTrigger>
      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>Google Calendar Integration</DialogTitle>
          <DialogDescription>
            Set up two-way sync between your tasks and Google Calendar
          </DialogDescription>
        </DialogHeader>
        
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <span className="font-medium">Status:</span>
            {getStatusBadge()}
          </div>

          {!calendarStatus.configured ? (
            <>
              <div className="bg-blue-50 border border-blue-200 rounded-lg p-4">
                <h4 className="font-medium text-blue-900 mb-2">Setup Instructions:</h4>
                <ol className="text-sm text-blue-800 space-y-1 list-decimal list-inside">
                  <li>Go to <a href="https://console.cloud.google.com/" target="_blank" rel="noopener noreferrer" className="underline">Google Cloud Console</a></li>
                  <li>Enable Google Calendar API for your project</li>
                  <li>Create OAuth2 credentials (Web application type)</li>
                  <li>Add this redirect URI: <code className="bg-blue-100 px-1 rounded">{BACKEND_URL}/api/auth/callback</code></li>
                  <li>Copy your Client ID and Client Secret below</li>
                </ol>
              </div>

              <div className="space-y-4">
                <div>
                  <Label htmlFor="client_id">Google Client ID</Label>
                  <Input
                    id="client_id"
                    placeholder="Your Google OAuth2 Client ID"
                    value={setupData.client_id}
                    onChange={(e) => setSetupData({...setupData, client_id: e.target.value})}
                  />
                </div>
                
                <div>
                  <Label htmlFor="client_secret">Google Client Secret</Label>
                  <Input
                    id="client_secret"
                    type="password"
                    placeholder="Your Google OAuth2 Client Secret"
                    value={setupData.client_secret}
                    onChange={(e) => setSetupData({...setupData, client_secret: e.target.value})}
                  />
                </div>

                <Button 
                  onClick={setupCalendar} 
                  disabled={isLoading}
                  className="w-full"
                >
                  {isLoading ? "Setting up..." : "Setup Calendar Integration"}
                </Button>
              </div>
            </>
          ) : (
            <div className="space-y-4">
              <div className="bg-green-50 border border-green-200 rounded-lg p-4">
                <h4 className="font-medium text-green-900 mb-2">✓ Configuration Complete</h4>
                <p className="text-sm text-green-800">
                  Client ID: {calendarStatus.client_id_preview}
                </p>
              </div>

              <div className="flex gap-2">
                <Button onClick={syncCalendar} className="flex-1">
                  <Calendar className="h-4 w-4 mr-2" />
                  Sync Now
                </Button>
                <Button variant="outline" onClick={disconnectCalendar} className="flex-1">
                  Disconnect
                </Button>
              </div>

              <div className="text-sm text-gray-600">
                <p><strong>Note:</strong> This is a demo implementation. In production, you would complete the OAuth2 flow to get access tokens for full calendar sync.</p>
              </div>
            </div>
          )}
        </div>
      </DialogContent>
    </Dialog>
  );
}

function App() {
  const [tasks, setTasks] = useState([]);
  const [filteredTasks, setFilteredTasks] = useState([]);
  const [stats, setStats] = useState({
    total_tasks: 0,
    completed_tasks: 0,
    pending_tasks: 0,
    in_progress_tasks: 0
  });
  const [categoryStats, setCategoryStats] = useState({
    difficulty: {},
    priority: {},
    time_estimate: {}
  });
  const [piggyBank, setPiggyBank] = useState({
    total_points: 0,
    current_milestone_points: 0,
    points_per_milestone: 15,
    progress_percentage: 0,
    total_rewards_earned: 0,
    points_to_next_reward: 15
  });
  const [rewards, setRewards] = useState([]);
  const [rewardHistory, setRewardHistory] = useState([]);
  const [newReward, setNewReward] = useState({ name: "", description: "" });
  const [isRewardDialogOpen, setIsRewardDialogOpen] = useState(false);
  const [deadlineStats, setDeadlineStats] = useState({
    overdue: 0,
    due_today: 0,
    due_soon: 0,
    safe: 0,
    no_deadline: 0,
    total_with_deadlines: 0
  });
  const [showDeadlineWarnings, setShowDeadlineWarnings] = useState(true);
  const [wsConnection, setWsConnection] = useState(null);
  const [connectionStatus, setConnectionStatus] = useState('disconnected');
  const [isCreateDialogOpen, setIsCreateDialogOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [filters, setFilters] = useState({
    difficulty: "",
    priority: "",
    time_estimate: "",
    status: "",
    deadline_status: ""
  });
  
  // Form state for creating new tasks
  const [newTask, setNewTask] = useState({
    title: "",
    description: "",
    difficulty: "middle",
    priority: "B",
    time_estimate: "medium_time",
    status: "pending",
    due_date: "",
    location: "",
    tags: "",
    recurrence: "none",
    recurrence_end_date: ""
  });

  // Fetch tasks from API
  const fetchTasks = async () => {
    try {
      const response = await axios.get(`${API}/tasks`, {
        params: {
          search: searchQuery || undefined,
          difficulty: filters.difficulty || undefined,
          priority: filters.priority || undefined,
          time_estimate: filters.time_estimate || undefined,
          status: filters.status || undefined,
          deadline_status: filters.deadline_status || undefined,
          sort_by_deadline: filters.deadline_status ? true : undefined,
          limit: 100
        }
      });
      
      let tasksData = response.data;
      
      // Client-side filtering for deadline status if needed
      if (filters.deadline_status) {
        tasksData = tasksData.filter(task => {
          const taskDeadlineStatus = getDeadlineStatus(task.due_date);
          return taskDeadlineStatus === filters.deadline_status;
        });
      }
      
      setTasks(tasksData);
      setFilteredTasks(tasksData);
    } catch (error) {
      console.error("Error fetching tasks:", error);
      toast.error("Failed to load tasks");
    }
  };

  // Fetch statistics
  const fetchStats = async () => {
    try {
      const [statsResponse, categoryResponse, piggyBankResponse, deadlineResponse] = await Promise.all([
        axios.get(`${API}/tasks/stats/summary`),
        axios.get(`${API}/tasks/stats/categories`),
        axios.get(`${API}/piggybank/status`),
        axios.get(`${API}/tasks/deadlines/summary`)
      ]);
      setStats(statsResponse.data);
      setCategoryStats(categoryResponse.data);
      setPiggyBank(piggyBankResponse.data);
      setDeadlineStats(deadlineResponse.data);
    } catch (error) {
      console.error("Error fetching stats:", error);
    }
  };

  // Fetch rewards
  const fetchRewards = async () => {
    try {
      const [rewardsResponse, historyResponse] = await Promise.all([
        axios.get(`${API}/rewards`),
        axios.get(`${API}/piggybank/history`)
      ]);
      setRewards(rewardsResponse.data);
      setRewardHistory(historyResponse.data);
    } catch (error) {
      console.error("Error fetching rewards:", error);
    }
  };

  // Create new reward
  const createReward = async () => {
    try {
      if (!newReward.name.trim()) {
        toast.error("Reward name is required");
        return;
      }

      await axios.post(`${API}/rewards`, newReward);
      toast.success("Reward added successfully!");
      
      setNewReward({ name: "", description: "" });
      setIsRewardDialogOpen(false);
      await fetchRewards();
    } catch (error) {
      console.error("Error creating reward:", error);
      toast.error("Failed to create reward");
    }
  };

  // Delete reward
  const deleteReward = async (rewardId) => {
    try {
      await axios.delete(`${API}/rewards/${rewardId}`);
      toast.success("Reward deleted successfully");
      await fetchRewards();
    } catch (error) {
      console.error("Error deleting reward:", error);
      toast.error("Failed to delete reward");
    }
  };

  // Fetch deadline statistics
  const fetchDeadlineStats = async () => {
    try {
      const response = await axios.get(`${API}/tasks/deadlines/summary`);
      setDeadlineStats(response.data);
    } catch (error) {
      console.error("Error fetching deadline stats:", error);
    }
  };

  // WebSocket connection management
  const connectWebSocket = () => {
    if (wsConnection) {
      wsConnection.close();
    }

    const ws = new WebSocket(WS_URL);
    
    ws.onopen = () => {
      console.log('WebSocket connected for real-time updates');
      setConnectionStatus('connected');
      setWsConnection(ws);
    };
    
    ws.onmessage = (event) => {
      try {
        const message = JSON.parse(event.data);
        handleWebSocketMessage(message);
      } catch (error) {
        console.error('Error parsing WebSocket message:', error);
      }
    };
    
    ws.onclose = () => {
      console.log('WebSocket disconnected');
      setConnectionStatus('disconnected');
      setWsConnection(null);
      
      // Reconnect after 5 seconds
      setTimeout(connectWebSocket, 5000);
    };
    
    ws.onerror = (error) => {
      console.error('WebSocket error:', error);
      setConnectionStatus('error');
    };
  };

  // Handle incoming WebSocket messages
  const handleWebSocketMessage = (message) => {
    if (message.type === 'task_update') {
      switch (message.action) {
        case 'created':
        case 'recurring_generated':
          // Refresh tasks and stats when new task is created
          fetchTasks();
          fetchStats();
          if (message.action === 'recurring_generated') {
            toast.success(`🔄 Recurring task generated: ${message.task.title}`);
          }
          break;
          
        case 'updated':
          // Refresh tasks and stats when task is updated
          fetchTasks();
          fetchStats();
          
          // Show points notification if points were awarded
          if (message.points_awarded) {
            const points = message.points_awarded;
            if (points.reward_earned && points.reward) {
              toast.success(
                <div>
                  <div className="font-bold">🎉 Milestone Reached!</div>
                  <div>+{points.points_awarded} points earned!</div>
                  <div>🎁 Reward: {points.reward.name}</div>
                  {points.reward.description && <div className="text-sm text-gray-600">{points.reward.description}</div>}
                </div>,
                { duration: 5000 }
              );
            }
          }
          break;
          
        case 'deleted':
        case 'cancelled':
          // Refresh tasks and stats when task is deleted/cancelled
          fetchTasks();
          fetchStats();
          if (message.action === 'cancelled') {
            toast.info(`🔄 Recurring task cancelled: ${message.task.title}`);
          }
          break;
      }
    }
  };

  // Create new task
  const createTask = async () => {
    try {
      if (!newTask.title.trim()) {
        toast.error("Task title is required");
        return;
      }

      const taskData = {
        ...newTask,
        due_date: newTask.due_date ? new Date(newTask.due_date).toISOString() : null,
        recurrence_end_date: newTask.recurrence_end_date ? new Date(newTask.recurrence_end_date).toISOString() : null
      };

      await axios.post(`${API}/tasks`, taskData);
      
      toast.success("Task created successfully");
      setIsCreateDialogOpen(false);
      setNewTask({
        title: "",
        description: "",
        difficulty: "middle",
        priority: "B",
        time_estimate: "medium_time",
        status: "pending",
        due_date: "",
        location: "",
        tags: "",
        recurrence: "none",
        recurrence_end_date: ""
      });
      
      await fetchTasks();
      await fetchStats();
    } catch (error) {
      console.error("Error creating task:", error);
      toast.error("Failed to create task");
    }
  };

  // Update task status
  const updateTaskStatus = async (taskId, newStatus) => {
    try {
      const task = tasks.find(t => t.id === taskId);
      const oldStatus = task?.status;
      
      await axios.put(`${API}/tasks/${taskId}`, { status: newStatus });
      
      // If task was completed, check for points and rewards
      if (newStatus === "completed" && oldStatus !== "completed" && task) {
        // Refresh piggy bank status to get updated points
        const piggyBankResponse = await axios.get(`${API}/piggybank/status`);
        const newBankStatus = piggyBankResponse.data;
        
        // Calculate points earned
        const pointsEarned = task.difficulty === "easy" ? 1 : task.difficulty === "middle" ? 2 : 3;
        
        // Check if reward was earned (milestone reached)
        if (newBankStatus.total_rewards_earned > piggyBank.total_rewards_earned) {
          // Fetch latest reward history to get the newest reward
          const historyResponse = await axios.get(`${API}/piggybank/history`);
          const latestReward = historyResponse.data[0];
          
          toast.success(
            <div>
              <div className="font-bold">🎉 Milestone Reached!</div>
              <div>+{pointsEarned} points earned!</div>
              <div>🎁 Reward: {latestReward?.reward_name || "Special Prize"}</div>
              {latestReward?.reward_description && <div className="text-sm text-gray-600">{latestReward.reward_description}</div>}
            </div>,
            { duration: 5000 }
          );
        } else {
          toast.success(`Task completed! +${pointsEarned} points earned 🎯`);
        }
        
        setPiggyBank(newBankStatus);
      } else {
        toast.success("Task updated successfully");
      }
      
      await fetchTasks();
      await fetchStats();
    } catch (error) {
      console.error("Error updating task:", error);
      toast.error("Failed to update task");
    }
  };

  // Delete task
  const deleteTask = async (taskId) => {
    try {
      await axios.delete(`${API}/tasks/${taskId}`);
      toast.success("Task deleted successfully");
      await fetchTasks();
      await fetchStats();
    } catch (error) {
      console.error("Error deleting task:", error);
      toast.error("Failed to delete task");
    }
  };

  // Apply filters and search
  useEffect(() => {
    fetchTasks();
  }, [searchQuery, filters]);

  // Initial load
  useEffect(() => {
    fetchTasks();
    fetchStats();
    fetchRewards();
    connectWebSocket();
    
    // Cleanup WebSocket on unmount
    return () => {
      if (wsConnection) {
        wsConnection.close();
      }
    };
  }, []);

  // Cleanup WebSocket effect
  useEffect(() => {
    return () => {
      if (wsConnection) {
        wsConnection.close();
      }
    };
  }, [wsConnection]);

  // Get priority color
  const getPriorityColor = (priority) => {
    switch (priority) {
      case "A": return "bg-red-100 text-red-800 border-red-200";
      case "B": return "bg-yellow-100 text-yellow-800 border-yellow-200";
      case "C": return "bg-green-100 text-green-800 border-green-200";
      default: return "bg-gray-100 text-gray-800 border-gray-200";
    }
  };

  // Get difficulty color
  const getDifficultyColor = (difficulty) => {
    switch (difficulty) {
      case "hard": return "bg-red-100 text-red-800 border-red-200";
      case "middle": return "bg-yellow-100 text-yellow-800 border-yellow-200";
      case "easy": return "bg-green-100 text-green-800 border-green-200";
      default: return "bg-gray-100 text-gray-800 border-gray-200";
    }
  };

  // Get time estimate color
  const getTimeColor = (timeEstimate) => {
    switch (timeEstimate) {
      case "long_time": return "bg-red-100 text-red-800 border-red-200";
      case "medium_time": return "bg-yellow-100 text-yellow-800 border-yellow-200";
      case "short_time": return "bg-green-100 text-green-800 border-green-200";
      default: return "bg-gray-100 text-gray-800 border-gray-200";
    }
  };

  // Get status icon
  const getStatusIcon = (status) => {
    switch (status) {
      case "completed": return <CheckCircle className="h-4 w-4 text-green-600" />;
      case "in_progress": return <Clock className="h-4 w-4 text-blue-600" />;
      case "pending": return <AlertCircle className="h-4 w-4 text-gray-600" />;
      default: return <AlertCircle className="h-4 w-4 text-gray-600" />;
    }
  };

  // Get recurrence label
  const getRecurrenceLabel = (recurrence) => {
    const labels = {
      "none": "No recurrence",
      "daily": "Every day",
      "every_two_days": "Every 2 days",
      "weekly": "Every week",
      "every_two_weeks": "Every 2 weeks",
      "monthly": "Every month",
      "every_three_months": "Every 3 months",
      "every_six_months": "Every 6 months",
      "yearly": "Every year"
    };
    return labels[recurrence] || "Unknown";
  };

  // Get recurrence color
  const getRecurrenceColor = (recurrence) => {
    if (recurrence === "none") return "bg-gray-100 text-gray-600 border-gray-200";
    return "bg-purple-100 text-purple-800 border-purple-200";
  };

  // Deadline helper functions
  const getDeadlineStatus = (dueDate) => {
    if (!dueDate) return "no_deadline";
    
    const now = new Date();
    const deadline = new Date(dueDate);
    const timeDiff = deadline.getTime() - now.getTime();
    
    if (timeDiff < 0) return "overdue";
    if (timeDiff < 86400000) return "due_today"; // 24 hours in ms
    if (timeDiff < 172800000) return "due_soon"; // 48 hours in ms
    return "safe";
  };

  const getDeadlineColor = (dueDate) => {
    const status = getDeadlineStatus(dueDate);
    switch (status) {
      case "overdue": return "bg-red-100 text-red-800 border-red-200";
      case "due_today": return "bg-orange-100 text-orange-800 border-orange-200";
      case "due_soon": return "bg-yellow-100 text-yellow-800 border-yellow-200";
      case "safe": return "bg-blue-100 text-blue-800 border-blue-200";
      default: return "bg-gray-100 text-gray-600 border-gray-200";
    }
  };

  const getDeadlineIcon = (dueDate) => {
    const status = getDeadlineStatus(dueDate);
    switch (status) {
      case "overdue": return "⚠️";
      case "due_today": return "🔔";
      case "due_soon": return "⏰";
      case "safe": return "📅";
      default: return "";
    }
  };

  const formatTimeRemaining = (dueDate) => {
    if (!dueDate) return "No deadline";
    
    const now = new Date();
    const deadline = new Date(dueDate);
    const timeDiff = deadline.getTime() - now.getTime();
    
    if (timeDiff < 0) {
      const overdue = Math.abs(timeDiff);
      if (overdue < 3600000) return `Overdue by ${Math.floor(overdue / 60000)} minutes`;
      if (overdue < 86400000) return `Overdue by ${Math.floor(overdue / 3600000)} hours`;
      return `Overdue by ${Math.floor(overdue / 86400000)} days`;
    } else {
      if (timeDiff < 3600000) return `${Math.floor(timeDiff / 60000)} minutes remaining`;
      if (timeDiff < 86400000) return `${Math.floor(timeDiff / 3600000)} hours remaining`;
      return `${Math.floor(timeDiff / 86400000)} days remaining`;
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50">
      <Toaster />
      
      <div className="container mx-auto px-4 py-8 max-w-7xl">
        {/* Header */}
        <div className="mb-8">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-4xl font-bold text-gray-900 mb-2">Task Organizer</h1>
              <p className="text-gray-600">Manage your ideas and tasks with smart categorization</p>
            </div>
            <div className="flex items-center gap-4">
              {/* Piggy Bank Progress Bar */}
              <div className="flex items-center gap-3 bg-white rounded-lg px-4 py-2 shadow-sm border">
                <div className="text-2xl">🐷</div>
                <div className="flex flex-col">
                  <div className="text-xs text-gray-500">Progress to Reward</div>
                  <div className="flex items-center gap-2">
                    <div className="w-24 bg-gray-200 rounded-full h-2">
                      <div 
                        className="bg-gradient-to-r from-pink-400 to-purple-500 h-2 rounded-full transition-all duration-300"
                        style={{ width: `${piggyBank.progress_percentage}%` }}
                      ></div>
                    </div>
                    <span className="text-xs font-medium text-gray-700">
                      {piggyBank.current_milestone_points}/{piggyBank.points_per_milestone}
                    </span>
                  </div>
                </div>
              </div>
              {/* Connection Status Indicator */}
              <div className={`flex items-center gap-2 px-2 py-1 rounded-full text-xs ${
                connectionStatus === 'connected' ? 'bg-green-100 text-green-700' :
                connectionStatus === 'error' ? 'bg-red-100 text-red-700' :
                'bg-yellow-100 text-yellow-700'
              }`}>
                <div className={`w-2 h-2 rounded-full ${
                  connectionStatus === 'connected' ? 'bg-green-500' :
                  connectionStatus === 'error' ? 'bg-red-500' :
                  'bg-yellow-500'
                }`}></div>
                {connectionStatus === 'connected' ? 'Live' : connectionStatus === 'error' ? 'Error' : 'Connecting...'}
              </div>
              
              <CalendarSetupDialog />
              <Dialog open={isCreateDialogOpen} onOpenChange={setIsCreateDialogOpen}>
                <DialogTrigger asChild>
                  <Button className="flex items-center gap-2">
                    <Plus className="h-4 w-4" />
                    New Task
                  </Button>
                </DialogTrigger>
                <DialogContent className="sm:max-w-md z-50">
                  <DialogHeader>
                    <DialogTitle>Create New Task</DialogTitle>
                    <DialogDescription>
                      Add a new task with smart categorization
                    </DialogDescription>
                  </DialogHeader>
                  <div className="space-y-4">
                    <div>
                      <Label htmlFor="title">Title *</Label>
                      <Input
                        data-testid="task-title-input"
                        id="title"
                        placeholder="Enter task title..."
                        value={newTask.title}
                        onChange={(e) => setNewTask({...newTask, title: e.target.value})}
                      />
                    </div>
                    
                    <div>
                      <Label htmlFor="description">Description</Label>
                      <Textarea
                        data-testid="task-description-input"
                        id="description"
                        placeholder="Enter task description..."
                        value={newTask.description}
                        onChange={(e) => setNewTask({...newTask, description: e.target.value})}
                      />
                    </div>

                    <div className="grid grid-cols-3 gap-4">
                      <div>
                        <Label htmlFor="difficulty">Difficulty</Label>
                        <Select value={newTask.difficulty} onValueChange={(value) => setNewTask({...newTask, difficulty: value})}>
                          <SelectTrigger data-testid="difficulty-select">
                            <SelectValue placeholder="Select difficulty" />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="easy">Easy</SelectItem>
                            <SelectItem value="middle">Middle</SelectItem>
                            <SelectItem value="hard">Hard</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>

                      <div>
                        <Label htmlFor="priority">Priority</Label>
                        <Select value={newTask.priority} onValueChange={(value) => setNewTask({...newTask, priority: value})}>
                          <SelectTrigger data-testid="priority-select">
                            <SelectValue placeholder="Select priority" />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="A">A (High)</SelectItem>
                            <SelectItem value="B">B (Medium)</SelectItem>
                            <SelectItem value="C">C (Low)</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>

                      <div>
                        <Label htmlFor="time_estimate">Time</Label>
                        <Select value={newTask.time_estimate} onValueChange={(value) => setNewTask({...newTask, time_estimate: value})}>
                          <SelectTrigger data-testid="time-select">
                            <SelectValue placeholder="Select time estimate" />
                          </SelectTrigger>
                          <SelectContent>
                            <SelectItem value="short_time">Short</SelectItem>
                            <SelectItem value="medium_time">Medium</SelectItem>
                            <SelectItem value="long_time">Long</SelectItem>
                          </SelectContent>
                        </Select>
                      </div>
                    </div>

                    <div>
                      <Label htmlFor="due_date">Due Date</Label>
                      <Input
                        data-testid="due-date-input"
                        id="due_date"
                        type="datetime-local"
                        value={newTask.due_date}
                        onChange={(e) => setNewTask({...newTask, due_date: e.target.value})}
                      />
                    </div>

                    <div>
                      <Label htmlFor="recurrence">Recurrence</Label>
                      <Select value={newTask.recurrence} onValueChange={(value) => setNewTask({...newTask, recurrence: value})}>
                        <SelectTrigger data-testid="recurrence-select">
                          <SelectValue placeholder="Select recurrence" />
                        </SelectTrigger>
                        <SelectContent>
                          <SelectItem value="none">No recurrence</SelectItem>
                          <SelectItem value="daily">Every day</SelectItem>
                          <SelectItem value="every_two_days">Every 2 days</SelectItem>
                          <SelectItem value="weekly">Every week</SelectItem>
                          <SelectItem value="every_two_weeks">Every 2 weeks</SelectItem>
                          <SelectItem value="monthly">Every month</SelectItem>
                          <SelectItem value="every_three_months">Every 3 months</SelectItem>
                          <SelectItem value="every_six_months">Every 6 months</SelectItem>
                          <SelectItem value="yearly">Every year</SelectItem>
                        </SelectContent>
                      </Select>
                    </div>

                    {newTask.recurrence !== "none" && (
                      <div>
                        <Label htmlFor="recurrence_end_date">Recurrence End Date (Optional)</Label>
                        <Input
                          data-testid="recurrence-end-date-input"
                          id="recurrence_end_date"
                          type="datetime-local"
                          value={newTask.recurrence_end_date}
                          onChange={(e) => setNewTask({...newTask, recurrence_end_date: e.target.value})}
                        />
                      </div>
                    )}

                    <div>
                      <Label htmlFor="tags">Tags (comma-separated)</Label>
                      <Input
                        data-testid="tags-input"
                        id="tags"
                        placeholder="work, urgent, meeting..."
                        value={newTask.tags}
                        onChange={(e) => setNewTask({...newTask, tags: e.target.value})}
                      />
                    </div>

                    <div className="flex justify-end gap-2">
                      <Button variant="outline" onClick={() => setIsCreateDialogOpen(false)}>
                        Cancel
                      </Button>
                      <Button data-testid="create-task-btn" onClick={createTask}>
                        Create Task
                      </Button>
                    </div>
                  </div>
                </DialogContent>
              </Dialog>
            </div>
          </div>
        </div>

        <Tabs defaultValue="tasks" className="w-full">
          <TabsList className="grid w-full grid-cols-3">
            <TabsTrigger value="tasks">Tasks</TabsTrigger>
            <TabsTrigger value="piggybank">🐷 Piggy Bank</TabsTrigger>
            <TabsTrigger value="analytics">Analytics</TabsTrigger>
          </TabsList>

          <TabsContent value="tasks" className="space-y-6">
            {/* Deadline Warnings */}
            {showDeadlineWarnings && (deadlineStats.overdue > 0 || deadlineStats.due_today > 0 || deadlineStats.due_soon > 0) && (
              <Card className="mb-6 border-l-4 border-l-red-500">
                <CardContent className="p-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <h3 className="font-semibold text-red-800 mb-2">⚠️ Deadline Alerts</h3>
                      <div className="flex flex-wrap gap-4 text-sm">
                        {deadlineStats.overdue > 0 && (
                          <div className="flex items-center gap-1 text-red-700">
                            <span className="font-medium">{deadlineStats.overdue}</span> overdue
                          </div>
                        )}
                        {deadlineStats.due_today > 0 && (
                          <div className="flex items-center gap-1 text-orange-700">
                            <span className="font-medium">{deadlineStats.due_today}</span> due today
                          </div>
                        )}
                        {deadlineStats.due_soon > 0 && (
                          <div className="flex items-center gap-1 text-yellow-700">
                            <span className="font-medium">{deadlineStats.due_soon}</span> due soon
                          </div>
                        )}
                      </div>
                    </div>
                    <Button 
                      variant="ghost" 
                      size="sm" 
                      onClick={() => setShowDeadlineWarnings(false)}
                      className="text-gray-500 hover:text-gray-700"
                    >
                      ✕
                    </Button>
                  </div>
                </CardContent>
              </Card>
            )}

            {/* Stats Cards */}
            <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
              <Card>
                <CardContent className="p-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm text-gray-600">Total Tasks</p>
                      <p className="text-2xl font-bold">{stats.total_tasks}</p>
                    </div>
                    <BarChart3 className="h-8 w-8 text-blue-600" />
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardContent className="p-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm text-gray-600">Completed</p>
                      <p className="text-2xl font-bold text-green-600">{stats.completed_tasks}</p>
                    </div>
                    <CheckCircle className="h-8 w-8 text-green-600" />
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardContent className="p-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm text-gray-600">In Progress</p>
                      <p className="text-2xl font-bold text-blue-600">{stats.in_progress_tasks}</p>
                    </div>
                    <Clock className="h-8 w-8 text-blue-600" />
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardContent className="p-4">
                  <div className="flex items-center justify-between">
                    <div>
                      <p className="text-sm text-gray-600">Pending</p>
                      <p className="text-2xl font-bold text-gray-600">{stats.pending_tasks}</p>
                    </div>
                    <AlertCircle className="h-8 w-8 text-gray-600" />
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Search and Filters */}
            <Card>
              <CardContent className="p-4">
                <div className="flex flex-col gap-4">
                  <div className="flex items-center gap-4">
                    <div className="flex-1">
                      <div className="relative">
                        <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 h-4 w-4 text-gray-400" />
                        <Input
                          data-testid="search-input"
                          placeholder="Search tasks..."
                          className="pl-10"
                          value={searchQuery}
                          onChange={(e) => setSearchQuery(e.target.value)}
                        />
                      </div>
                    </div>
                    <Button variant="outline" size="sm">
                      <Filter className="h-4 w-4 mr-2" />
                      Filters
                    </Button>
                  </div>

                  <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                    <Select value={filters.difficulty || ""} onValueChange={(value) => setFilters({...filters, difficulty: value === "all" ? "" : value})}>
                      <SelectTrigger>
                        <SelectValue placeholder="All Difficulties" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">All Difficulties</SelectItem>
                        <SelectItem value="easy">Easy</SelectItem>
                        <SelectItem value="middle">Middle</SelectItem>
                        <SelectItem value="hard">Hard</SelectItem>
                      </SelectContent>
                    </Select>

                    <Select value={filters.priority || ""} onValueChange={(value) => setFilters({...filters, priority: value === "all" ? "" : value})}>
                      <SelectTrigger>
                        <SelectValue placeholder="All Priorities" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">All Priorities</SelectItem>
                        <SelectItem value="A">A (High)</SelectItem>
                        <SelectItem value="B">B (Medium)</SelectItem>
                        <SelectItem value="C">C (Low)</SelectItem>
                      </SelectContent>
                    </Select>

                    <Select value={filters.time_estimate || ""} onValueChange={(value) => setFilters({...filters, time_estimate: value === "all" ? "" : value})}>
                      <SelectTrigger>
                        <SelectValue placeholder="All Time Estimates" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">All Time Estimates</SelectItem>
                        <SelectItem value="short_time">Short</SelectItem>
                        <SelectItem value="medium_time">Medium</SelectItem>
                        <SelectItem value="long_time">Long</SelectItem>
                      </SelectContent>
                    </Select>

                    <Select value={filters.status || ""} onValueChange={(value) => setFilters({...filters, status: value === "all" ? "" : value})}>
                      <SelectTrigger>
                        <SelectValue placeholder="All Statuses" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">All Statuses</SelectItem>
                        <SelectItem value="pending">Pending</SelectItem>
                        <SelectItem value="in_progress">In Progress</SelectItem>
                        <SelectItem value="completed">Completed</SelectItem>
                        <SelectItem value="cancelled">Cancelled</SelectItem>
                      </SelectContent>
                    </Select>

                    <Select value={filters.deadline_status || ""} onValueChange={(value) => setFilters({...filters, deadline_status: value === "all" ? "" : value})}>
                      <SelectTrigger>
                        <SelectValue placeholder="All Deadlines" />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">All Deadlines</SelectItem>
                        <SelectItem value="overdue">⚠️ Overdue</SelectItem>
                        <SelectItem value="due_today">🔔 Due Today</SelectItem>
                        <SelectItem value="due_soon">⏰ Due Soon</SelectItem>
                        <SelectItem value="safe">📅 Safe</SelectItem>
                        <SelectItem value="no_deadline">No Deadline</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>
              </CardContent>
            </Card>

            {/* Tasks List */}
            <div className="grid gap-4">
              {filteredTasks.length === 0 ? (
                <Card>
                  <CardContent className="p-8 text-center">
                    <div className="space-y-4">
                      <div className="text-4xl mb-4">📝</div>
                      <p className="text-gray-500 mb-4">No tasks found. Create your first task!</p>
                      <Button 
                        onClick={() => setIsCreateDialogOpen(true)}
                        className="mx-auto"
                        data-testid="empty-state-create-task-btn"
                      >
                        <Plus className="h-4 w-4 mr-2" />
                        Create Your First Task
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              ) : (
                filteredTasks.map((task) => (
                  <Card key={task.id} data-testid={`task-card-${task.id}`} className="hover:shadow-md transition-shadow">
                    <CardContent className="p-4">
                      <div className="flex items-start justify-between">
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-2">
                            {getStatusIcon(task.status)}
                            <h3 className="font-semibold text-lg">{task.title}</h3>
                          </div>
                          
                          {task.description && (
                            <p className="text-gray-600 mb-3">{task.description}</p>
                          )}
                          
                          <div className="flex flex-wrap items-center gap-2 mb-3">
                            <Badge className={getPriorityColor(task.priority)}>
                              Priority {task.priority}
                            </Badge>
                            <Badge className={getDifficultyColor(task.difficulty)}>
                              {task.difficulty.charAt(0).toUpperCase() + task.difficulty.slice(1)}
                            </Badge>
                            <Badge className={getTimeColor(task.time_estimate)}>
                              {task.time_estimate.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())}
                            </Badge>
                            <Badge variant="outline">
                              {task.status.replace('_', ' ').replace(/\b\w/g, l => l.toUpperCase())}
                            </Badge>
                            {task.recurrence && task.recurrence !== "none" && (
                              <Badge className={getRecurrenceColor(task.recurrence)}>
                                🔄 {getRecurrenceLabel(task.recurrence)}
                              </Badge>
                            )}
                          </div>

                          {task.tags && (
                            <div className="flex flex-wrap gap-1 mb-2">
                              {task.tags.split(',').map((tag, index) => (
                                <Badge key={index} variant="secondary" className="text-xs">
                                  {tag.trim()}
                                </Badge>
                              ))}
                            </div>
                          )}

                          {task.due_date && (
                            <div className="flex items-center gap-2 mt-2">
                              <Badge className={getDeadlineColor(task.due_date)}>
                                {getDeadlineIcon(task.due_date)} {formatTimeRemaining(task.due_date)}
                              </Badge>
                              <span className="text-sm text-gray-500">
                                Due: {new Date(task.due_date).toLocaleDateString()} at {new Date(task.due_date).toLocaleTimeString([], {hour: '2-digit', minute:'2-digit'})}
                              </span>
                            </div>
                          )}
                        </div>

                        <div className="flex items-center gap-2 ml-4">
                          {task.status !== "completed" && (
                            <Button 
                              size="sm" 
                              variant="outline"
                              onClick={() => updateTaskStatus(task.id, task.status === "pending" ? "in_progress" : "completed")}
                              data-testid={`update-status-btn-${task.id}`}
                            >
                              {task.status === "pending" ? "Start" : "Complete"}
                            </Button>
                          )}
                          <Button 
                            size="sm" 
                            variant="destructive"
                            onClick={() => deleteTask(task.id)}
                            data-testid={`delete-task-btn-${task.id}`}
                          >
                            Delete
                          </Button>
                        </div>
                      </div>
                    </CardContent>
                  </Card>
                ))
              )}
              
              {/* Quick Add Task Card - Always visible at the end of the list */}
              <Card className="border-2 border-dashed border-gray-300 hover:border-blue-400 transition-colors cursor-pointer" onClick={() => setIsCreateDialogOpen(true)}>
                <CardContent className="p-6 text-center">
                  <div className="flex items-center justify-center gap-3 text-gray-500 hover:text-blue-600 transition-colors">
                    <Plus className="h-5 w-5" />
                    <span className="font-medium">Add New Task</span>
                  </div>
                </CardContent>
              </Card>
            </div>
          </TabsContent>

          <TabsContent value="piggybank" className="space-y-6">
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {/* Piggy Bank Status */}
              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2">
                    <span className="text-2xl">🐷</span>
                    Piggy Bank Status
                  </CardTitle>
                  <CardDescription>
                    Your points and reward progress
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-4">
                  <div className="grid grid-cols-2 gap-4">
                    <div className="bg-blue-50 rounded-lg p-4">
                      <div className="text-2xl font-bold text-blue-600">{piggyBank.total_points}</div>
                      <div className="text-sm text-blue-700">Total Points</div>
                    </div>
                    <div className="bg-purple-50 rounded-lg p-4">
                      <div className="text-2xl font-bold text-purple-600">{piggyBank.total_rewards_earned}</div>
                      <div className="text-sm text-purple-700">Rewards Earned</div>
                    </div>
                  </div>

                  <div>
                    <div className="flex justify-between items-center mb-2">
                      <span className="text-sm font-medium">Progress to Next Reward</span>
                      <span className="text-sm text-gray-600">{piggyBank.current_milestone_points}/{piggyBank.points_per_milestone}</span>
                    </div>
                    <div className="w-full bg-gray-200 rounded-full h-3">
                      <div 
                        className="bg-gradient-to-r from-pink-400 to-purple-500 h-3 rounded-full transition-all duration-500"
                        style={{ width: `${piggyBank.progress_percentage}%` }}
                      ></div>
                    </div>
                    <div className="text-xs text-gray-500 mt-1">
                      {piggyBank.points_to_next_reward} points until next reward!
                    </div>
                  </div>

                  <div className="bg-yellow-50 border border-yellow-200 rounded-lg p-3">
                    <div className="text-sm">
                      <div className="font-medium text-yellow-800">Point System:</div>
                      <div className="text-yellow-700 mt-1">
                        Easy tasks: 1 point • Medium tasks: 2 points • Hard tasks: 3 points
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>

              {/* Rewards Management */}
              <Card>
                <CardHeader>
                  <div className="flex items-center justify-between">
                    <div>
                      <CardTitle className="flex items-center gap-2">
                        <span className="text-xl">🎁</span>
                        My Rewards
                      </CardTitle>
                      <CardDescription>
                        Manage your custom reward collection
                      </CardDescription>
                    </div>
                    <Dialog open={isRewardDialogOpen} onOpenChange={setIsRewardDialogOpen}>
                      <DialogTrigger asChild>
                        <Button size="sm">
                          <Plus className="h-4 w-4 mr-2" />
                          Add Reward
                        </Button>
                      </DialogTrigger>
                      <DialogContent className="sm:max-w-md">
                        <DialogHeader>
                          <DialogTitle>Add New Reward</DialogTitle>
                          <DialogDescription>
                            Create a custom reward for completing milestones
                          </DialogDescription>
                        </DialogHeader>
                        <div className="space-y-4">
                          <div>
                            <Label htmlFor="reward-name">Reward Name *</Label>
                            <Input
                              id="reward-name"
                              placeholder="e.g., Buy a coffee, Watch a movie..."
                              value={newReward.name}
                              onChange={(e) => setNewReward({...newReward, name: e.target.value})}
                            />
                          </div>
                          
                          <div>
                            <Label htmlFor="reward-description">Description (Optional)</Label>
                            <Textarea
                              id="reward-description"
                              placeholder="Add more details about this reward..."
                              value={newReward.description}
                              onChange={(e) => setNewReward({...newReward, description: e.target.value})}
                            />
                          </div>

                          <div className="flex justify-end gap-2">
                            <Button variant="outline" onClick={() => setIsRewardDialogOpen(false)}>
                              Cancel
                            </Button>
                            <Button onClick={createReward}>
                              Add Reward
                            </Button>
                          </div>
                        </div>
                      </DialogContent>
                    </Dialog>
                  </div>
                </CardHeader>
                <CardContent>
                  <div className="space-y-3 max-h-64 overflow-y-auto">
                    {rewards.length === 0 ? (
                      <div className="text-center py-6 text-gray-500">
                        <span className="text-2xl mb-2 block">🎁</span>
                        No rewards added yet. Create some exciting rewards for yourself!
                      </div>
                    ) : (
                      rewards.map((reward) => (
                        <div key={reward.id} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
                          <div className="flex-1">
                            <div className="font-medium">{reward.name}</div>
                            {reward.description && (
                              <div className="text-sm text-gray-600">{reward.description}</div>
                            )}
                          </div>
                          <Button 
                            variant="ghost" 
                            size="sm" 
                            onClick={() => deleteReward(reward.id)}
                            className="text-red-600 hover:text-red-700"
                          >
                            Delete
                          </Button>
                        </div>
                      ))
                    )}
                  </div>
                </CardContent>
              </Card>

              {/* Recent Rewards History */}
              {rewardHistory.length > 0 && (
                <Card className="lg:col-span-2">
                  <CardHeader>
                    <CardTitle className="flex items-center gap-2">
                      <span className="text-xl">🏆</span>
                      Recent Rewards Earned
                    </CardTitle>
                  </CardHeader>
                  <CardContent>
                    <div className="space-y-3">
                      {rewardHistory.slice(0, 5).map((history, index) => (
                        <div key={history.id} className="flex items-center gap-4 p-3 bg-gradient-to-r from-purple-50 to-pink-50 rounded-lg">
                          <div className="text-2xl">🎉</div>
                          <div className="flex-1">
                            <div className="font-medium">{history.reward_name}</div>
                            {history.reward_description && (
                              <div className="text-sm text-gray-600">{history.reward_description}</div>
                            )}
                            <div className="text-xs text-gray-500 mt-1">
                              Milestone #{history.points_milestone} • {new Date(history.earned_at).toLocaleDateString()}
                            </div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </CardContent>
                </Card>
              )}
            </div>
          </TabsContent>

          <TabsContent value="analytics" className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
              {/* Difficulty Breakdown */}
              <Card>
                <CardHeader>
                  <CardTitle>Difficulty Breakdown</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-2">
                    {Object.entries(categoryStats.difficulty || {}).map(([difficulty, count]) => (
                      <div key={difficulty} className="flex justify-between items-center">
                        <span className="capitalize">{difficulty}</span>
                        <Badge className={getDifficultyColor(difficulty)}>{count}</Badge>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>

              {/* Priority Breakdown */}
              <Card>
                <CardHeader>
                  <CardTitle>Priority Breakdown</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-2">
                    {Object.entries(categoryStats.priority || {}).map(([priority, count]) => (
                      <div key={priority} className="flex justify-between items-center">
                        <span>Priority {priority}</span>
                        <Badge className={getPriorityColor(priority)}>{count}</Badge>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>

              {/* Time Estimate Breakdown */}
              <Card>
                <CardHeader>
                  <CardTitle>Time Estimate Breakdown</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-2">
                    {Object.entries(categoryStats.time_estimate || {}).map(([timeEstimate, count]) => (
                      <div key={timeEstimate} className="flex justify-between items-center">
                        <span className="capitalize">{timeEstimate.replace('_', ' ')}</span>
                        <Badge className={getTimeColor(timeEstimate)}>{count}</Badge>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>

              {/* Recurrence Breakdown */}
              <Card>
                <CardHeader>
                  <CardTitle>Recurrence Breakdown</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-2">
                    {Object.entries(categoryStats.recurrence || {}).map(([recurrence, count]) => (
                      <div key={recurrence} className="flex justify-between items-center">
                        <span className="text-sm">{getRecurrenceLabel(recurrence)}</span>
                        <Badge className={getRecurrenceColor(recurrence)}>{count}</Badge>
                      </div>
                    ))}
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Deadline Analysis */}
            <Card className="mt-6">
              <CardHeader>
                <CardTitle>📅 Deadline Analysis</CardTitle>
                <CardDescription>
                  Overview of task deadlines and urgency levels
                </CardDescription>
              </CardHeader>
              <CardContent>
                <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                  <div className="bg-red-50 rounded-lg p-4 text-center">
                    <div className="text-2xl font-bold text-red-600">{deadlineStats.overdue}</div>
                    <div className="text-sm text-red-700">Overdue</div>
                  </div>
                  <div className="bg-orange-50 rounded-lg p-4 text-center">
                    <div className="text-2xl font-bold text-orange-600">{deadlineStats.due_today}</div>
                    <div className="text-sm text-orange-700">Due Today</div>
                  </div>
                  <div className="bg-yellow-50 rounded-lg p-4 text-center">
                    <div className="text-2xl font-bold text-yellow-600">{deadlineStats.due_soon}</div>
                    <div className="text-sm text-yellow-700">Due Soon</div>
                  </div>
                  <div className="bg-blue-50 rounded-lg p-4 text-center">
                    <div className="text-2xl font-bold text-blue-600">{deadlineStats.safe}</div>
                    <div className="text-sm text-blue-700">Safe</div>
                  </div>
                  <div className="bg-gray-50 rounded-lg p-4 text-center">
                    <div className="text-2xl font-bold text-gray-600">{deadlineStats.no_deadline}</div>
                    <div className="text-sm text-gray-700">No Deadline</div>
                  </div>
                </div>
                
                {deadlineStats.total_with_deadlines > 0 && (
                  <div className="mt-4 p-4 bg-blue-50 rounded-lg">
                    <div className="text-sm">
                      <strong>Deadline Coverage:</strong> {deadlineStats.total_with_deadlines} out of {deadlineStats.total_with_deadlines + deadlineStats.no_deadline} tasks have deadlines
                      ({Math.round((deadlineStats.total_with_deadlines / (deadlineStats.total_with_deadlines + deadlineStats.no_deadline)) * 100)}%)
                    </div>
                  </div>
                )}
              </CardContent>
            </Card>
          </TabsContent>
        </Tabs>
      </div>

      {/* Floating Action Button for Quick Task Creation */}
      <button
        onClick={() => setIsCreateDialogOpen(true)}
        className="fixed bottom-6 right-6 w-14 h-14 bg-gradient-to-r from-blue-500 to-purple-600 hover:from-blue-600 hover:to-purple-700 text-white rounded-full shadow-lg hover:shadow-xl transform hover:scale-110 transition-all duration-200 flex items-center justify-center z-[9999]"
        data-testid="floating-add-task-btn"
        title="Quick Add Task"
      >
        <Plus className="h-6 w-6" />
      </button>
    </div>
  );
}

export default App;